
import httpx
import pytest

from app.integrations.electroco_adapter import ElectroCoAdapter
from app.integrations.electroco_v2_adapter import ElectroCoV2Adapter
from app.integrations.timeout_policy import (
    BILLER_TIMEOUT_SECONDS,
    BillerTimeoutError,
)


class TimeoutClient:
    def __init__(self):
        self.received_timeout = None

    def post(self, path, **kwargs):
        self.received_timeout = kwargs.get("timeout")
        raise httpx.ReadTimeout("Request timed out")

    def get(self, path, **kwargs):
        self.received_timeout = kwargs.get("timeout")
        raise httpx.ReadTimeout("Request timed out")

    def request(self, method, path, **kwargs):
        self.received_timeout = kwargs.get("timeout")
        raise httpx.ReadTimeout("Request timed out")


def test_electroco_v1_payment_timeout():
    client = TimeoutClient()
    adapter = ElectroCoAdapter(client)

    with pytest.raises(BillerTimeoutError):
        adapter.send_payment(
            biller_code="ELECTROCO",
            amount="100.00",
            payment_ref="PAY-001",
            bill_reference="BILL-001",
        )

    assert client.received_timeout == BILLER_TIMEOUT_SECONDS


def test_electroco_v1_status_timeout():
    client = TimeoutClient()
    adapter = ElectroCoAdapter(client)

    with pytest.raises(BillerTimeoutError):
        adapter.query_status(biller_code="ELECTROCO", payment_ref="PAY-001")

    assert client.received_timeout == BILLER_TIMEOUT_SECONDS


def test_electroco_v2_payment_timeout():
    client = TimeoutClient()
    adapter = ElectroCoV2Adapter(
        client,
        api_key="test-key",
        secret_key="test-secret",
    )

    with pytest.raises(BillerTimeoutError):
        adapter.send_payment(
            biller_code="ELECTROCO",
            amount="100.00",
            payment_ref="PAY-002",
            bill_reference="BILL-002",
        )

    assert client.received_timeout == BILLER_TIMEOUT_SECONDS


def test_electroco_v2_status_timeout():
    client = TimeoutClient()
    adapter = ElectroCoV2Adapter(
        client,
        api_key="test-key",
        secret_key="test-secret",
    )

    with pytest.raises(BillerTimeoutError):
        adapter.query_status(biller_code="ELECTROCO", payment_ref="PAY-002")

    assert client.received_timeout == BILLER_TIMEOUT_SECONDS
