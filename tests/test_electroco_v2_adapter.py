import hashlib
import hmac
import json

import httpx

from app.integrations.electroco_v2_adapter import ElectroCoV2Adapter

SECRET_KEY = "test-secret"
API_KEY = "electroco-test"
TIMESTAMP = "1800000000"
def create_adapter(handler):
    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="http://electroco.test",
    )
    adapter = ElectroCoV2Adapter(
        client=client,
        api_key=API_KEY,
        secret_key=SECRET_KEY,
        clock=lambda: int(TIMESTAMP),
    )

    return adapter, client


def expected_signature(method, path, timestamp, body):
    message = (
        f"{method}\n{path}\n{timestamp}\n"
    ).encode() + body

    return hmac.new(
        SECRET_KEY.encode(),
        message,
        hashlib.sha256,
    ).hexdigest()


def test_inquire_bill_uses_v2_fields_and_signature():
    def handler(request):
        body = request.content

        assert request.url.path == "/api/v2/inquiries"
        assert request.method == "POST"

        payload = json.loads(body)

        assert payload == {"meter_id": "123456789"}

        assert request.headers["X-Key-Id"] == API_KEY
        assert request.headers["X-Timestamp"] == TIMESTAMP

        assert request.headers["X-Signature"] == expected_signature(
            "POST",
            "/api/v2/inquiries",
            TIMESTAMP,
            body,
        )

        return httpx.Response(
            200,
            json={"bill_id": "BILL-001", "amount_piasters": 35000},
        )

    adapter, client = create_adapter(handler)

    result = adapter.inquire_bill({"meter_number": "123456789"})

    assert result["bill_id"] == "BILL-001"
    assert result["amount_piasters"] == 35000

    client.close()


def test_send_payment_converts_egp_to_piasters():
    def handler(request):
        payload = json.loads(request.content)

        assert request.url.path == "/api/v2/payments"
        assert payload == {
            "payment_id": "PAY-001",
            "bill_id": "BILL-001",
            "amount_piasters": 35000,
        }

        return httpx.Response(
            200,
            json={"status": "success", "payment_id": "PAY-001"},
        )

    adapter, client = create_adapter(handler)

    result = adapter.send_payment(
        biller_code="ELECTROCO",
        amount="350.00",
        payment_ref="PAY-001",
        bill_reference="BILL-001",
    )

    assert result["status"] == "COMPLETED"

    client.close()


def test_query_status_uses_v2_payment_id_and_signature():
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/api/v2/payments/PAY-001"

        assert request.headers["X-Signature"] == expected_signature(
            "GET",
            "/api/v2/payments/PAY-001",
            TIMESTAMP,
            b"",
        )

        return httpx.Response(
            200,
            json={"payment_id": "PAY-001", "status": "completed"},
        )

    adapter, client = create_adapter(handler)

    result = adapter.query_status(biller_code="ELECTROCO", payment_ref="PAY-001")

    assert result["status"] == "COMPLETED"

    client.close()
