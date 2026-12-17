from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from mock_billers.electroco.main import INVOICES, PAYMENTS, app


@pytest.fixture(autouse=True)
def reset_data():
    INVOICES.clear()
    INVOICES.update({
        "BILL-001": {
            "amount_egp": Decimal("350.00"),
            "status": "UNPAID"
        }
    })

    PAYMENTS.clear()
def test_make_payment_successfully():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

    assert response.status_code == 200

    data = response.json()

    assert data["payment_reference"] == "PAY-101"
    assert data["bill_reference"] == "BILL-001"
    assert data["status"] == "success"
    assert data["paid_amount_egp"] == "350.00"

    assert INVOICES["BILL-001"]["status"] == "PAID"
    assert "PAY-101" in PAYMENTS    

def test_duplicate_payment_returns_previous_result():
    with TestClient(app) as client:
        first_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

        second_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert second_response.json() == first_response.json()

    assert len(PAYMENTS) == 1

def test_duplicate_payment_with_different_amount_returns_409():
    with TestClient(app) as client:
        first_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

        second_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "500.00"
            }
        )

    assert first_response.status_code == 200
    assert second_response.status_code == 409

    assert second_response.json()["detail"] == (
        "Payment reference already used with different data"
    )

    assert len(PAYMENTS) == 1
    assert INVOICES["BILL-001"]["status"] == "PAID"

def test_new_payment_reference_for_paid_invoice_returns_409():
    with TestClient(app) as client:
        first_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

        second_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-102",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

    assert first_response.status_code == 200
    assert second_response.status_code == 409

    assert second_response.json()["detail"] == (
        "Invoice has already been paid"
    )

    assert len(PAYMENTS) == 1
    assert "PAY-102" not in PAYMENTS    

@pytest.mark.parametrize(
    "amount",
    ["invalid", "0", "-100", "NaN", "Infinity"]
)
def test_invalid_payment_amount_returns_400(amount):
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": amount
            }
        )

    assert response.status_code == 400
    assert INVOICES["BILL-001"]["status"] == "UNPAID"
    assert "PAY-101" not in PAYMENTS



def test_duplicate_payment_with_different_bill_returns_409():
    with TestClient(app) as client:
        first_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-001",
                "amount_egp": "350.00"
            }
        )

        second_response = client.post(
            "/api/v1/payments",
            json={
                "payment_reference": "PAY-101",
                "bill_reference": "BILL-002",
                "amount_egp": "350.00"
            }
        )

    assert first_response.status_code == 200
    assert second_response.status_code == 409

    assert second_response.json()["detail"] == (
        "Payment reference already used with different data"
    )

    assert len(PAYMENTS) == 1
    assert PAYMENTS["PAY-101"]["bill_reference"] == "BILL-001"
    assert INVOICES["BILL-001"]["status"] == "PAID"
