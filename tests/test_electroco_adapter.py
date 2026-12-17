
import httpx
import pytest
from fastapi.testclient import TestClient

from app.integrations.electroco_adapter import ElectroCoAdapter
from mock_billers.electroco.main import app


def test_inquire_bill_sends_request_and_returns_bill():
    captured = {}

    def mock_electroco(request):
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["body"] = request.read()

        return httpx.Response(
            200,
            json={
                "request_id": "REQ-001",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00",
                "currency": "EGP",
                "status": "success"
            }
        )

    transport = httpx.MockTransport(mock_electroco)

    with httpx.Client(
        transport=transport,
        base_url="http://electroco.test"
    ) as client:

        adapter = ElectroCoAdapter(client=client)

        result = adapter.inquire_bill({
            "meter_number": "123456789"
        })

    assert captured["method"] == "POST"

    assert captured["url"] == (
        "http://electroco.test/api/v1/inquiries"
    )

    assert captured["body"] == (
        b'{"meter_number":"123456789"}'
    )

    assert result["bill_reference"] == "BILL-001"
    assert result["amount_egp"] == "350.00"
    assert result["status"] == "success"


def test_electroco_adapter_integrates_with_mock_server():
    with TestClient(app) as client:
        adapter = ElectroCoAdapter(client=client)

        result = adapter.inquire_bill({
            "meter_number": "123456789"
        })

    assert result["request_id"] == "REQ-001"
    assert result["bill_reference"] == "BILL-001"
    assert result["amount_egp"] == "350.00"
    assert result["currency"] == "EGP"
    assert result["status"] == "success"



def test_inquire_bill_returns_404_for_unknown_meter():
    with TestClient(app) as client:
        adapter = ElectroCoAdapter(client=client)

        with pytest.raises(httpx.HTTPStatusError) as exc_info:
            adapter.inquire_bill({
                "meter_number": "999999999"
            })

    assert exc_info.value.response.status_code == 404

    error_data = exc_info.value.response.json()

    assert error_data["detail"]["code"] == "METER_NOT_FOUND"


def test_inquire_bill_returns_400_for_missing_meter():
    with TestClient(app) as client:
        adapter = ElectroCoAdapter(client=client)

        with pytest.raises(httpx.HTTPStatusError) as exc_info:
             adapter.inquire_bill({})

    assert exc_info.value.response.status_code == 400

    error_data = exc_info.value.response.json()

    assert error_data["detail"] == "meter_number is required"


def test_send_payment_successfully():
    def mock_response(request):
        assert request.method == "POST"
        assert request.url.path == "/api/v1/payments"

        assert request.read() == (
            b'{"payment_reference":"PAY-101",'
            b'"bill_reference":"BILL-001",'
            b'"amount_egp":"350.00"}'
        )

        return httpx.Response(
            200,
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "status": "success",
                "paid_amount_egp": "350.00"
            }
        )

    client = httpx.Client(
        transport=httpx.MockTransport(mock_response),
        base_url="http://electroco.test"
    )

    adapter = ElectroCoAdapter(client)

    result = adapter.send_payment(
        biller_code="ELECTROCO",
        amount="350.00",
        payment_ref="PAY-101",
        bill_reference="BILL-001",
    )

    assert result["status"] == "COMPLETED"
    assert result["paid_amount_egp"] == "350.00"


def test_send_payment_raises_error_on_conflict():
    def mock_response(request):
        return httpx.Response(
            409,
            json={"detail": "Invoice has already been paid"}
        )

    client = httpx.Client(
        transport=httpx.MockTransport(mock_response),
        base_url="http://electroco.test"
    )

    adapter = ElectroCoAdapter(client)

    with pytest.raises(httpx.HTTPStatusError):
        adapter.send_payment(
            biller_code="ELECTROCO",
            amount="350.00",
            payment_ref="PAY-102",
            bill_reference="BILL-001",
        )

def test_query_status_returns_payment_successfully():
    def mock_response(request):
        assert request.method == "GET"
        assert request.url.path == "/api/v1/payments/PAY-101"

        return httpx.Response(
            200,
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "status": "success",
                "paid_amount_egp": "350.00"
            }
        )

    client = httpx.Client(
        transport=httpx.MockTransport(mock_response),
        base_url="http://electroco.test"
    )

    adapter = ElectroCoAdapter(client)

    result = adapter.query_status(biller_code="ELECTROCO", payment_ref="PAY-101")

    assert result["status"] == "COMPLETED"
    assert result["payment_reference"] == "PAY-101"


def test_query_status_raises_404_for_unknown_payment():
    def mock_response(request):
        return httpx.Response(
            404,
            json={"detail": "Payment not found"}
        )

    client = httpx.Client(
        transport=httpx.MockTransport(mock_response),
        base_url="http://electroco.test"
    )

    adapter = ElectroCoAdapter(client)

    with pytest.raises(httpx.HTTPStatusError):
        adapter.query_status(biller_code="ELECTROCO", payment_ref="PAY-999")