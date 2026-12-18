import importlib.util
import sys
import types
from decimal import Decimal
from typing import ClassVar

import pytest

from app.modules.payment.adapters.biller_wrapper import BillerClientWrapper
from app.modules.payment.adapters.fakes import (
    FakeBiller,
    FakeEventBus,
    FakeSmsGateway,
    FakeWallet,
    NotificationConsumer,
)
from app.modules.payment.adapters.member2_adapters import (
    FeeServiceAdapter,
    FraudServiceAdapter,
)
from app.modules.payment.callback_handler import PaymentCallbackHandler
from app.modules.payment.commands.base import PaymentContext
from app.modules.payment.commands.pay_bill_command import PayBillCommand
from app.modules.payment.invoker import PaymentCommandInvoker


def _module_exists(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ModuleNotFoundError, ValueError):
        return False


def _ensure_member2_stubs():
    """Uses Member 2's real services if present; otherwise loads matching local stubs for branch isolation."""
    if _module_exists("app.modules.fees.service") and _module_exists("app.modules.fraud.service"):
        return

    sys.modules.setdefault("app", types.ModuleType("app"))
    sys.modules.setdefault("app.modules", types.ModuleType("app.modules"))

    fees_mod = types.ModuleType("app.modules.fees")
    fees_svc_mod = types.ModuleType("app.modules.fees.service")

    class StubFeeService:
        def calculate_fee(self, service_type: str, amount: Decimal, biller_id=None):
            if service_type.lower() not in ("electricity", "water", "mobile", "internet"):
                raise ValueError("Unsupported service type")
            fee = Decimal("2.50")
            return {"bill_amount": amount, "fee_amount": fee, "total_amount": amount + fee}

        def calculate_commission(self, fee_amount: Decimal, payment_status: str, commission_rate=Decimal("0.40")):
            commission = (
                Decimal("0.00")
                if payment_status.lower() != "completed"
                else (fee_amount * commission_rate)
            )
            return {
                "fee_amount": fee_amount,
                "commission_rate": commission_rate,
                "commission_amount": commission,
            }

    fees_svc_mod.FeeService = StubFeeService
    sys.modules["app.modules.fees"] = fees_mod
    sys.modules["app.modules.fees.service"] = fees_svc_mod

    fraud_mod = types.ModuleType("app.modules.fraud")
    fraud_svc_mod = types.ModuleType("app.modules.fraud.service")

    class StubFraudService:
        DAILY_LIMITS: ClassVar[dict[str, Decimal]] = {
            "basic": Decimal(5000),
            "verified": Decimal(30000),
        }

        def check_payment(self, user_id, amount, verification_level, daily_total=Decimal(0)):
            amt = Decimal(amount)
            if amt < Decimal(5) or amt > Decimal(10000):
                return False, "Amount must be between 5 and 10000 EGP"
            limit = self.DAILY_LIMITS.get(verification_level.lower())
            if limit is None:
                return False, "Invalid verification level"
            if Decimal(daily_total) + amt > limit:
                return False, "Daily limit exceeded"
            return True, "Payment passed fraud checks"

    fraud_svc_mod.FraudService = StubFraudService
    sys.modules["app.modules.fraud"] = fraud_mod
    sys.modules["app.modules.fraud.service"] = fraud_svc_mod


@pytest.fixture
def member2_services(isolated_test_database):
    _ensure_member2_stubs()
    from app.modules.fees.service import FeeService
    from app.modules.fraud.service import FraudService

    return FeeService(), FraudService(), isolated_test_database


def test_hard_case_3_aquaco_failure_releases_hold_and_publishes_failed_event(member2_services):
    fee_svc, fraud_svc, session_factory = member2_services
    wallet = FakeWallet()
    biller = FakeBiller(status="FAILED", reason="AQUACO_ERROR")
    bus = FakeEventBus()
    sms_gateway = FakeSmsGateway(fail_attempts=0)
    notifier = NotificationConsumer(sms_gateway=sms_gateway, max_retries=3)
    bus.subscribe("PaymentFailed", notifier.handle_event)

    ctx = PaymentContext(
        payment_ref="PAY-20261215-0003",
        user_id=101,
        biller_code="AQUACO",
        amount=Decimal("150.00"),
        bill_reference="BILL-AQUA-9001",
    )
    cmd = PayBillCommand(
        context=ctx,
        fraud_client=FraudServiceAdapter(fraud_svc, verification_level="basic"),
        fee_client=FeeServiceAdapter(fee_svc, session_factory=session_factory),
        wallet_client=wallet,
        biller_client=biller,
        event_bus=bus,
    )
    invoker = PaymentCommandInvoker()

    result = invoker.run(cmd)

    assert result.status == "Failed"
    assert result.failure_reason == "AQUACO_ERROR"
    assert biller.calls[0]["bill_reference"] == "BILL-AQUA-9001"
    assert len(wallet.holds) == 1
    assert wallet.released_holds == [result.hold_id]
    assert wallet.captured_holds == []
    assert len(bus.published_events) == 1
    assert bus.published_events[0]["eventType"] == "PaymentFailed"
    assert bus.published_events[0]["paymentRef"] == "PAY-20261215-0003"
    assert "commissionAmount" in bus.published_events[0]
    assert len(sms_gateway.sent_messages) == 1
    assert notifier.records[-1]["status"] == "Sent"


def test_hard_case_5_sms_outage_does_not_fail_completed_payment_and_marks_undelivered(member2_services):
    fee_svc, fraud_svc, session_factory = member2_services
    wallet = FakeWallet()
    biller = FakeBiller(status="COMPLETED")
    bus = FakeEventBus()
    sms_gateway = FakeSmsGateway(fail_attempts=3)
    notifier = NotificationConsumer(sms_gateway=sms_gateway, max_retries=3)
    bus.subscribe("PaymentCompleted", notifier.handle_event)

    ctx = PaymentContext(
        payment_ref="PAY-20261215-0005",
        user_id=202,
        biller_code="ELECTROCO",
        amount=Decimal("250.00"),
        bill_reference="BILL-ELEC-5005",
    )
    cmd = PayBillCommand(
        context=ctx,
        fraud_client=FraudServiceAdapter(fraud_svc, verification_level="basic"),
        fee_client=FeeServiceAdapter(fee_svc, session_factory=session_factory),
        wallet_client=wallet,
        biller_client=biller,
        event_bus=bus,
    )
    invoker = PaymentCommandInvoker()

    result = invoker.run(cmd)

    assert result.status == "Completed"
    assert biller.calls[0]["bill_reference"] == "BILL-ELEC-5005"
    assert len(wallet.holds) == 1
    assert wallet.captured_holds == [result.hold_id]
    assert wallet.released_holds == []
    assert len(bus.published_events) == 1
    assert bus.published_events[0]["eventType"] == "PaymentCompleted"
    assert sms_gateway.attempts == 3
    assert len(sms_gateway.sent_messages) == 0
    assert notifier.records[-1]["status"] == "Undelivered"


def test_unknown_biller_response_keeps_hold_and_sets_unknown_status(member2_services):
    fee_svc, fraud_svc, session_factory = member2_services
    wallet = FakeWallet()
    biller = FakeBiller(status="UNKNOWN", reason="UPSTREAM_TIMEOUT")
    bus = FakeEventBus()

    ctx = PaymentContext(
        payment_ref="PAY-20261215-0006",
        user_id=303,
        biller_code="TOPUPNET",
        amount=Decimal("100.00"),
        bill_reference="BILL-TOPUP-6006",
    )
    cmd = PayBillCommand(
        context=ctx,
        fraud_client=FraudServiceAdapter(fraud_svc, verification_level="basic"),
        fee_client=FeeServiceAdapter(fee_svc, session_factory=session_factory),
        wallet_client=wallet,
        biller_client=biller,
        event_bus=bus,
    )
    invoker = PaymentCommandInvoker()

    result = invoker.run(cmd)

    assert result.status == "Unknown"
    assert len(wallet.holds) == 1
    assert wallet.captured_holds == []
    assert wallet.released_holds == []
    assert len(bus.published_events) == 0


def test_compensate_is_idempotent_and_never_releases_hold_twice(member2_services):
    fee_svc, fraud_svc, session_factory = member2_services
    wallet = FakeWallet()
    biller = FakeBiller(status="FAILED", reason="AQUACO_ERROR")
    bus = FakeEventBus()

    ctx = PaymentContext(
        payment_ref="PAY-20261215-0007",
        user_id=404,
        biller_code="AQUACO",
        amount=Decimal("80.00"),
        bill_reference="BILL-AQUA-7007",
    )
    cmd = PayBillCommand(
        context=ctx,
        fraud_client=FraudServiceAdapter(fraud_svc, verification_level="basic"),
        fee_client=FeeServiceAdapter(fee_svc, session_factory=session_factory),
        wallet_client=wallet,
        biller_client=biller,
        event_bus=bus,
    )

    cmd.execute()
    cmd.compensate()

    expected_hold_id = ctx.hold_id
    assert expected_hold_id is not None
    assert wallet.released_holds == [expected_hold_id]
    assert len(bus.published_events) == 1


def test_notification_consumer_ignores_duplicate_event_ids():
    sms_gateway = FakeSmsGateway(fail_attempts=0)
    notifier = NotificationConsumer(sms_gateway=sms_gateway, max_retries=3)
    event = {
        "eventId": "evt-unique-001",
        "eventType": "PaymentCompleted",
        "paymentRef": "PAY-20261215-0008",
        "userId": 505,
        "amount": "120.00",
        "status": "Completed",
    }

    first = notifier.handle_event(event)
    second = notifier.handle_event(event)

    assert first["status"] == "Sent"
    assert second["status"] == "DuplicateIgnored"
    assert len(sms_gateway.sent_messages) == 1
def test_biller_wrapper_timeout_keeps_hold_as_unknown(member2_services):
    fee_svc, fraud_svc, session_factory = member2_services
    wallet = FakeWallet()
    bus = FakeEventBus()

    class TimeoutBillerAdapter:
        def send_payment(self, **kwargs):
            raise TimeoutError("Provider timed out")

        def query_status(self, **kwargs):
            return {"status": "UNKNOWN", "reason": "STILL_PROCESSING"}

    ctx = PaymentContext(
        payment_ref="PAY-20261217-0010",
        user_id=606,
        biller_code="TOPUPNET",
        amount=Decimal("50.00"),
        mobile_number="01012345678",
    )
    cmd = PayBillCommand(
        context=ctx,
        fraud_client=FraudServiceAdapter(fraud_svc, verification_level="basic"),
        fee_client=FeeServiceAdapter(fee_svc, session_factory=session_factory),
        wallet_client=wallet,
        biller_client=BillerClientWrapper(TimeoutBillerAdapter()),
        event_bus=bus,
    )

    result = PaymentCommandInvoker().run(cmd)

    assert result.status == "Unknown"
    assert len(wallet.holds) == 1
    assert wallet.captured_holds == []
    assert wallet.released_holds == []
    assert len(bus.published_events) == 0


def test_topupnet_callback_handler_is_idempotent():
    wallet = FakeWallet()
    bus = FakeEventBus()
    hold_id = wallet.hold_funds(user_id=707, amount=Decimal("52.50"), payment_ref="PAY-20261217-0011")

    ctx = PaymentContext(
        payment_ref="PAY-20261217-0011",
        user_id=707,
        biller_code="TOPUPNET",
        amount=Decimal("50.00"),
        mobile_number="01099887766",
        hold_id=hold_id,
        status="Pending",
    )
    handler = PaymentCallbackHandler(wallet_client=wallet, event_bus=bus)

    handler.handle(ctx, status="COMPLETED")
    handler.handle(ctx, status="COMPLETED")  # Duplicate callback

    assert ctx.status == "Completed"
    assert wallet.captured_holds == [hold_id]
    assert wallet.released_holds == []
    assert len(bus.published_events) == 1
    assert bus.published_events[0]["eventType"] == "PaymentCompleted"
