import pytest
from fastapi.testclient import TestClient

from app.integrations.topupnet_adapter import TopUpNetAdapter
from mock_billers.topupnet.main import app, reset_data


@pytest.fixture
def adapter():
    reset_data()
    client = TestClient(app)
    yield TopUpNetAdapter(client)
    client.close()


def test_send_payment_returns_accepted(adapter):
    result = adapter.send_payment(
        biller_code="TOPUPNET",
        amount="100.00",
        payment_ref="PAY-001",
        mobile_number="01012345678",
    )

    assert result["payment_reference"] == "PAY-001"
    assert result["transaction_id"] == "TOPUP-PAY-001"
    assert result["status"] == "PENDING"


def test_query_status_returns_current_status(adapter):
    adapter.send_payment(
        biller_code="TOPUPNET",
        amount="50",
        payment_ref="PAY-002",
        mobile_number="01012345678",
    )

    result = adapter.query_status(biller_code="TOPUPNET", payment_ref="TOPUP-PAY-002")

    assert result["transaction_id"] == "TOPUP-PAY-002"
    assert result["status"] == "PENDING"


@pytest.mark.parametrize("amount", ["4", "10001", "-10", "10.999", "NaN"])
def test_send_payment_rejects_invalid_amount(adapter, amount):
    with pytest.raises(ValueError):
        adapter.send_payment(
            biller_code="TOPUPNET",
            amount=amount,
            payment_ref="PAY-003",
            mobile_number="01012345678",
        )


def test_send_payment_rejects_missing_mobile_number(adapter):
    with pytest.raises(ValueError):
        adapter.send_payment(
            biller_code="TOPUPNET",
            amount="100",
            payment_ref="PAY-004",
        )


def test_send_payment_rejects_missing_reference(adapter):
    with pytest.raises(ValueError):
        adapter.send_payment(
            biller_code="TOPUPNET",
            amount="100",
            payment_ref="",
            mobile_number="01012345678",
        )


def test_inquire_bill_is_not_supported(adapter):
    with pytest.raises(NotImplementedError):
        adapter.inquire_bill({})
