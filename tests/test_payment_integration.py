"""Integration tests: Member 4 payment flow  <->  Member 3 biller adapters + TopUpNet webhook."""
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.topupnet_callbacks import reset_callbacks
from app.integrations.aquaco_adapter import AquaCoAdapter
from app.integrations.timeout_policy import BillerTimeoutError
from app.main import app
from app.modules.payment.adapters.biller_factory import build_biller_router
from app.modules.payment.adapters.biller_router import BillerRouter
from app.modules.payment.adapters.biller_wrapper import BillerClientWrapper
from app.modules.payment.adapters.fakes import FakeEventBus, FakeWallet
from app.modules.payment.service import (
    PaymentService,
    get_payment_service,
    payment_ref_from_topupnet_transaction,
    set_payment_service,
)
from mock_billers.aquaco.main import app as aquaco_app
from mock_billers.electroco.main import app as electroco_app
from mock_billers.topupnet.main import app as topupnet_app
from mock_billers.topupnet.main import reset_data as reset_topupnet


class AllowAllFraud:
    def validate(self, user_id, biller_code, amount):
        return None


class FlatFee:
    def calculate_fee(self, biller_code, amount):
        return Decimal("2.50")

    def calculate_commission(self, biller_code, amount, status="completed"):
        return Decimal("1.00")


@pytest.fixture
def env():
    reset_callbacks()
    reset_topupnet()

    topupnet_client = TestClient(topupnet_app)
    aquaco_client = TestClient(aquaco_app)
    electroco_client = TestClient(electroco_app)

    router = build_biller_router(
        electroco_client=electroco_client,
        aquaco_client=aquaco_client,
        topupnet_client=topupnet_client,
        electroco_version="v2",
        electroco_api_key="test-key",
        electroco_secret_key="test-secret",
    )
    wallet = FakeWallet()
    bus = FakeEventBus()
    service = PaymentService(
        fraud_client=AllowAllFraud(),
        fee_client=FlatFee(),
        wallet_client=wallet,
        biller_client=router,
        event_bus=bus,
    )
    set_payment_service(service)

    with TestClient(app) as api:
        yield {"api": api, "service": service, "wallet": wallet, "bus": bus, "router": router}

    set_payment_service(None)
    for client in (topupnet_client, aquaco_client, electroco_client):
        client.close()


def _pay_topup(service, ref="PAY-INT-001"):
    return service.pay_bill(
        payment_ref=ref,
        user_id=1,
        biller_code="TOPUPNET",
        amount=Decimal("50.00"),
        mobile_number="01012345678",
    )


def test_transaction_id_maps_back_to_payment_ref():
    assert payment_ref_from_topupnet_transaction("TOPUP-PAY-1") == "PAY-1"
    assert payment_ref_from_topupnet_transaction("PAY-1") == "PAY-1"


def test_topupnet_payment_is_pending_and_keeps_hold(env):
    ctx = _pay_topup(env["service"])

    assert ctx.status == "Pending"
    assert len(env["wallet"].holds) == 1
    assert env["wallet"].captured_holds == []
    assert env["wallet"].released_holds == []


def test_success_webhook_captures_hold_and_publishes_completed(env):
    ctx = _pay_topup(env["service"])

    response = env["api"].post(
        "/api/v1/webhooks/topupnet",
        json={"callback_id": "CB-1", "transaction_id": "TOPUP-PAY-INT-001", "status": "success"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "received"
    assert response.json()["payment_status"] == "Completed"
    assert ctx.status == "Completed"
    assert env["wallet"].captured_holds == [ctx.hold_id]
    assert [e["eventType"] for e in env["bus"].published_events] == ["PaymentCompleted"]


def test_failed_webhook_releases_hold_and_publishes_failed(env):
    ctx = _pay_topup(env["service"])

    response = env["api"].post(
        "/api/v1/webhooks/topupnet",
        json={"callback_id": "CB-2", "transaction_id": "TOPUP-PAY-INT-001", "status": "failed"},
    )

    assert response.json()["payment_status"] == "Failed"
    assert ctx.status == "Failed"
    assert env["wallet"].released_holds == [ctx.hold_id]
    assert env["wallet"].captured_holds == []
    assert [e["eventType"] for e in env["bus"].published_events] == ["PaymentFailed"]


def test_duplicate_webhook_with_new_callback_id_does_not_double_capture(env):
    ctx = _pay_topup(env["service"])
    payload = {"transaction_id": "TOPUP-PAY-INT-001", "status": "success"}

    env["api"].post("/api/v1/webhooks/topupnet", json={"callback_id": "CB-3", **payload})
    env["api"].post("/api/v1/webhooks/topupnet", json={"callback_id": "CB-4", **payload})

    assert env["wallet"].captured_holds == [ctx.hold_id]
    assert len(env["bus"].published_events) == 1


def test_duplicate_callback_id_is_still_ignored(env):
    _pay_topup(env["service"])
    payload = {"callback_id": "CB-5", "transaction_id": "TOPUP-PAY-INT-001", "status": "success"}

    first = env["api"].post("/api/v1/webhooks/topupnet", json=payload)
    second = env["api"].post("/api/v1/webhooks/topupnet", json=payload)

    assert first.json()["status"] == "received"
    assert second.json()["status"] == "duplicate_ignored"
    assert len(env["bus"].published_events) == 1


def test_webhook_for_unknown_payment_is_acknowledged_without_error(env):
    response = env["api"].post(
        "/api/v1/webhooks/topupnet",
        json={"callback_id": "CB-6", "transaction_id": "TOPUP-NOPE", "status": "success"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "received"
    assert "payment_status" not in response.json()


def test_webhook_works_when_no_payment_service_configured():
    reset_callbacks()
    set_payment_service(None)
    assert get_payment_service() is None

    with TestClient(app) as api:
        response = api.post(
            "/api/v1/webhooks/topupnet",
            json={"callback_id": "CB-7", "transaction_id": "TOPUP-1", "status": "success"},
        )

    assert response.status_code == 200


def test_reconcile_uses_biller_status_query_for_pending_payment(env):
    ctx = _pay_topup(env["service"], ref="PAY-INT-002")
    # Provider finished the top-up but the webhook never reached us.
    topupnet_app_client = TestClient(topupnet_app)
    topupnet_app_client.post(
        "/mock/callbacks",
        json={"callback_id": "MOCK-1", "transaction_id": "TOPUP-PAY-INT-002", "status": "success"},
    )

    result = env["service"].reconcile("PAY-INT-002")

    assert result is ctx
    assert ctx.status == "Completed"
    assert env["wallet"].captured_holds == [ctx.hold_id]
    topupnet_app_client.close()


def test_reconcile_unknown_payment_returns_none(env):
    assert env["service"].reconcile("PAY-DOES-NOT-EXIST") is None


def test_topupnet_amount_below_minimum_fails_and_releases_hold(env):
    ctx = env["service"].pay_bill(
        payment_ref="PAY-INT-003",
        user_id=1,
        biller_code="TOPUPNET",
        amount=Decimal("1.00"),
        mobile_number="01012345678",
    )

    assert ctx.status == "Failed"
    assert env["wallet"].released_holds == [ctx.hold_id]


def test_router_resolves_aliases_and_rejects_unknown_biller(env):
    router = env["router"]

    assert router._resolve("mobile") is router._resolve("TOPUPNET")
    assert router._resolve("water") is router._resolve("AQUACO")
    assert router._resolve("electricity") is router._resolve("ELECTROCO")
    with pytest.raises(ValueError):
        router._resolve("INTERNET")


def test_wrapper_maps_member3_timeout_to_unknown():
    class TimingOutAdapter:
        def send_payment(self, **kwargs):
            raise BillerTimeoutError("TopUpNet payment")

    response = BillerClientWrapper(TimingOutAdapter()).pay(
        biller_code="TOPUPNET", amount=Decimal(50), payment_ref="PAY-X"
    )

    assert response.status == "UNKNOWN"


def test_wrapper_maps_network_error_to_unknown():
    class DownAdapter:
        def send_payment(self, **kwargs):
            raise httpx.ConnectError("connection refused")

        def query_status(self, **kwargs):
            raise httpx.ConnectError("connection refused")

    wrapper = BillerClientWrapper(DownAdapter())

    assert wrapper.pay(biller_code="X", amount=Decimal(5), payment_ref="P").status == "UNKNOWN"
    assert wrapper.query_status("X", "P").status == "UNKNOWN"


def _http_error(code):
    request = httpx.Request("POST", "http://biller/test")
    return httpx.HTTPStatusError("boom", request=request, response=httpx.Response(code, request=request))


def test_wrapper_maps_http_5xx_to_unknown_and_4xx_to_failed():
    class Adapter:
        def __init__(self, code):
            self.code = code

        def send_payment(self, **kwargs):
            raise _http_error(self.code)

        def query_status(self, **kwargs):
            raise _http_error(self.code)

    assert BillerClientWrapper(Adapter(503)).pay(biller_code="X", amount=Decimal(5), payment_ref="P").status == "UNKNOWN"
    failed = BillerClientWrapper(Adapter(400)).pay(biller_code="X", amount=Decimal(5), payment_ref="P")
    assert failed.status == "FAILED"
    assert failed.reason == "BILLER_HTTP_400"
    # A failing status query must never be read as "payment failed".
    assert BillerClientWrapper(Adapter(404)).query_status("X", "P").status == "UNKNOWN"


def test_real_adapters_satisfy_wrapper_contract():
    # The wrapper calls send_payment/query_status with keyword args; the real adapters must accept them.
    client = TestClient(aquaco_app)
    router = BillerRouter({"AQUACO": BillerClientWrapper(AquaCoAdapter(client))})
    with pytest.raises(ValueError):
        router.pay("AQUACO", Decimal(10), "PAY-1")  # AquaCo requires bill_reference
    client.close()



def test_payment_api_duplicate_reference_returns_original_result(env):
    payload = {
        "user_id": 1,
        "biller_code": "TOPUPNET",
        "amount": "50.00",
        "payment_ref": "PAY-IDEMPOTENCY-001",
        "mobile_number": "01012345678",
    }

    first = env["api"].post("/api/v1/payments", json=payload)
    second = env["api"].post("/api/v1/payments", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json() == first.json()
    assert len(env["wallet"].holds) == 1


def test_payment_api_rejects_reused_reference_with_different_data(env):
    payload = {
        "user_id": 1,
        "biller_code": "TOPUPNET",
        "amount": "50.00",
        "payment_ref": "PAY-IDEMPOTENCY-002",
        "mobile_number": "01012345678",
    }

    first = env["api"].post("/api/v1/payments", json=payload)
    changed = {**payload, "amount": "60.00"}
    second = env["api"].post("/api/v1/payments", json=changed)

    assert first.status_code == 201
    assert second.status_code == 409
    assert len(env["wallet"].holds) == 1
