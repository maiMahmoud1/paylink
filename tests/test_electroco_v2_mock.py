import hashlib
import hmac
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app.integrations.electroco_v2_adapter import ElectroCoV2Adapter
from mock_billers.electroco.main import INVOICES, PAYMENTS, app

API_KEY = "electroco-test"
SECRET_KEY = "test-secret"


@pytest.fixture
def client():
    INVOICES["BILL-001"]["status"] = "UNPAID"
    PAYMENTS.clear()

    with TestClient(app) as test_client:
        yield test_client

    INVOICES["BILL-001"]["status"] = "UNPAID"
    PAYMENTS.clear()


def create_signature(method, path, timestamp, body):
    message = (
        f"{method}\n{path}\n{timestamp}\n"
    ).encode() + body

    return hmac.new(
        SECRET_KEY.encode(),
        message,
        hashlib.sha256,
    ).hexdigest()


def create_headers(method, path, body, api_key=API_KEY, secret=SECRET_KEY):
    timestamp = str(int(time.time()))

    return {
        "X-Key-Id": api_key,
        "X-Timestamp": timestamp,
        "X-Signature": create_signature(
            method,
            path,
            timestamp,
            body,
        ),
    }


def send_payment(adapter, payment):
    return adapter.send_payment(
        biller_code="ELECTROCO",
        amount=payment["amount_egp"],
        payment_ref=payment["payment_reference"],
        bill_reference=payment["bill_reference"],
    )


def test_v2_adapter_integrates_with_mock_server(client):
    adapter = ElectroCoV2Adapter(
        client=client,
        api_key=API_KEY,
        secret_key=SECRET_KEY,
    )

    inquiry = adapter.inquire_bill({"meter_number": "123456789"})

    assert inquiry["bill_id"] == "BILL-001"
    assert inquiry["amount_piasters"] == 35000

    payment = send_payment(adapter, {
        "payment_reference": "PAY-V2-001",
        "bill_reference": "BILL-001",
        "amount_egp": "350.00",
    })

    assert payment["status"] == "COMPLETED"

    status = adapter.query_status(
        biller_code="ELECTROCO",
        payment_ref="PAY-V2-001",
    )

    assert status["payment_id"] == "PAY-V2-001"
    assert status["status"] == "COMPLETED"


def test_v2_mock_rejects_invalid_signature(client):
    path = "/api/v2/inquiries"
    body = json.dumps(
        {"meter_id": "123456789"},
        separators=(",", ":"),
    ).encode()

    headers = create_headers("POST", path, body)
    headers["X-Signature"] = "invalid-signature"

    response = client.post(
        path,
        content=body,
        headers=headers,
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid signature"


def test_v2_mock_rejects_invalid_api_key(client):
    path = "/api/v2/inquiries"
    body = json.dumps(
        {"meter_id": "123456789"},
        separators=(",", ":"),
    ).encode()

    headers = create_headers(
        "POST",
        path,
        body,
        api_key="wrong-key",
    )

    response = client.post(
        path,
        content=body,
        headers=headers,
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid API key"


def test_v2_mock_rejects_expired_timestamp(client):
    path = "/api/v2/inquiries"
    body = json.dumps(
        {"meter_id": "123456789"},
        separators=(",", ":"),
    ).encode()

    timestamp = str(int(time.time()) - 600)

    headers = {
        "X-Key-Id": API_KEY,
        "X-Timestamp": timestamp,
        "X-Signature": create_signature(
            "POST",
            path,
            timestamp,
            body,
        ),
    }

    response = client.post(
        path,
        content=body,
        headers=headers,
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Expired timestamp"

def test_v2_payment_is_idempotent_for_same_payment_id(client):
    adapter = ElectroCoV2Adapter(
        client=client,
        api_key=API_KEY,
        secret_key=SECRET_KEY,
    )

    payment = {
        "payment_reference": "PAY-IDEMPOTENT-001",
        "bill_reference": "BILL-001",
        "amount_egp": "350.00",
    }

    first_response = send_payment(adapter, payment)
    second_response = send_payment(adapter, payment)

    assert first_response == second_response
    assert INVOICES["BILL-001"]["status"] == "PAID"
    assert len(PAYMENTS) == 1


def test_v2_rejects_same_payment_id_with_different_data(client):
    adapter = ElectroCoV2Adapter(
        client=client,
        api_key=API_KEY,
        secret_key=SECRET_KEY,
    )

    first_payment = {
        "payment_reference": "PAY-IDEMPOTENT-002",
        "bill_reference": "BILL-001",
        "amount_egp": "350.00",
    }

    different_payment = {
        "payment_reference": "PAY-IDEMPOTENT-002",
        "bill_reference": "BILL-001",
        "amount_egp": "300.00",
    }

    send_payment(adapter, first_payment)

    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        send_payment(adapter, different_payment)

    assert exc_info.value.response.status_code == 409
    assert len(PAYMENTS) == 1


def test_v2_rejects_payment_with_wrong_invoice_amount(client):
    adapter = ElectroCoV2Adapter(
        client=client,
        api_key=API_KEY,
        secret_key=SECRET_KEY,
    )

    payment = {
        "payment_reference": "PAY-WRONG-AMOUNT",
        "bill_reference": "BILL-001",
        "amount_egp": "300.00",
    }

    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        send_payment(adapter, payment)

    assert exc_info.value.response.status_code == 400
    assert INVOICES["BILL-001"]["status"] == "UNPAID"
    assert len(PAYMENTS) == 0