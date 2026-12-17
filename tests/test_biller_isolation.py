
import httpx
import pytest

from app.integrations.aquaco_adapter import AquaCoAdapter
from app.integrations.electroco_adapter import ElectroCoAdapter
from app.integrations.timeout_policy import BillerTimeoutError
from app.integrations.topupnet_adapter import TopUpNetAdapter

AQUACO_RESPONSE = b"""<?xml version="1.0"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <GetWaterBillResponse>
            <BillReference>WATER-001</BillReference>
            <Amount>250</Amount>
        </GetWaterBillResponse>
    </soap:Body>
</soap:Envelope>"""


@pytest.mark.parametrize(
    "failed_biller",
    ["electroco", "aquaco", "topupnet"],
)
def test_failure_of_one_biller_does_not_affect_others(failed_biller):
    def handler(biller):
        def respond(request):
            if biller == failed_biller:
                if biller == "electroco":
                    raise httpx.ReadTimeout(
                        "ElectroCo unavailable",
                        request=request,
                    )
                raise httpx.ConnectError(
                    f"{biller} unavailable",
                    request=request,
                )

            if biller == "electroco":
                return httpx.Response(
                    200,
                    json={"status": "success"},
                )

            if biller == "aquaco":
                return httpx.Response(
                    200,
                    content=AQUACO_RESPONSE,
                )

            return httpx.Response(
                200,
                json={
                    "payment_reference": "PAY-001",
                    "transaction_id": "TOPUP-001",
                    "status": "accepted",
                },
            )

        return respond

    clients = {
        name: httpx.Client(
            base_url=f"http://{name}.test",
            transport=httpx.MockTransport(handler(name)),
        )
        for name in ["electroco", "aquaco", "topupnet"]
    }

    adapters = {
        "electroco": ElectroCoAdapter(clients["electroco"]),
        "aquaco": AquaCoAdapter(clients["aquaco"]),
        "topupnet": TopUpNetAdapter(clients["topupnet"]),
    }

    def call_biller(name):
        if name == "electroco":
            return adapters[name].send_payment(
                biller_code="ELECTROCO",
                amount="100.00",
                payment_ref="PAY-001",
                bill_reference="BILL-001",
            )

        if name == "aquaco":
            return adapters[name].inquire_bill({
                "account_number": "12345",
            })

        return adapters[name].send_payment(
            biller_code="TOPUPNET",
            amount="100.00",
            payment_ref="PAY-001",
            mobile_number="01012345678",
        )

    try:
        expected_error = (
            BillerTimeoutError
            if failed_biller == "electroco"
            else httpx.ConnectError
        )

        with pytest.raises(expected_error):
            call_biller(failed_biller)

        for biller in adapters:
            if biller == failed_biller:
                continue

            result = call_biller(biller)
            assert result

    finally:
        for client in clients.values():
            client.close()
