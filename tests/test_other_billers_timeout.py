
import httpx
import pytest

from app.integrations.aquaco_adapter import AquaCoAdapter
from app.integrations.timeout_policy import (
    BILLER_TIMEOUT_SECONDS,
    BillerTimeoutError,
)
from app.integrations.topupnet_adapter import TopUpNetAdapter


class TimeoutClient:
    def __init__(self):
        self.received_timeout = None

    def post(self, path, **kwargs):
        self.received_timeout = kwargs.get("timeout")
        raise httpx.ReadTimeout("Request timed out")

    def get(self, path, **kwargs):
        self.received_timeout = kwargs.get("timeout")
        raise httpx.ReadTimeout("Request timed out")


@pytest.mark.parametrize(
    "operation",
    ["inquire_bill", "send_payment", "query_status"],
)
def test_aquaco_requests_use_timeout(operation):
    client = TimeoutClient()
    adapter = AquaCoAdapter(client)

    with pytest.raises(BillerTimeoutError):
        if operation == "inquire_bill":
            adapter.inquire_bill({"account_number": "12345"})
        elif operation == "send_payment":
            adapter.send_payment(
                biller_code="AQUACO",
                amount="250.00",
                payment_ref="PAY-001",
                bill_reference="WATER-001",
            )
        else:
            adapter.query_status(biller_code="AQUACO", payment_ref="PAY-001")

    assert client.received_timeout == BILLER_TIMEOUT_SECONDS


@pytest.mark.parametrize(
    "operation",
    ["send_payment", "query_status"],
)
def test_topupnet_requests_use_timeout(operation):
    client = TimeoutClient()
    adapter = TopUpNetAdapter(client)

    with pytest.raises(BillerTimeoutError):
        if operation == "send_payment":
            adapter.send_payment(
                biller_code="TOPUPNET",
                amount="100.00",
                payment_ref="PAY-001",
                mobile_number="01012345678",
            )
        else:
            adapter.query_status(biller_code="TOPUPNET", payment_ref="TOPUP-001")

    assert client.received_timeout == BILLER_TIMEOUT_SECONDS
