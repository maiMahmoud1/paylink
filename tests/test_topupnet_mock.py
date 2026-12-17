import pytest
from fastapi.testclient import TestClient

from mock_billers.topupnet.main import app, reset_data


@pytest.fixture
def client():
    reset_data()
    with TestClient(app) as test_client:
        yield test_client


def create_topup(client, reference="PAY-001"):
    return client.post(
        "/api/v1/topups",
        json={
            "payment_reference": reference,
            "mobile_number": "01012345678",
            "amount_egp": "100.00",
        },
    )


def test_create_topup_returns_accepted(client):
    response = create_topup(client)

    assert response.status_code == 200
    assert response.json()["status"] == "accepted"


def test_duplicate_payment_reference_is_idempotent(client):
    first = create_topup(client)
    second = create_topup(client)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["transaction_id"] == second.json()["transaction_id"]


def test_reusing_reference_with_different_data_returns_conflict(client):
    create_topup(client)

    response = client.post(
        "/api/v1/topups",
        json={
            "payment_reference": "PAY-001",
            "mobile_number": "01099999999",
            "amount_egp": "100.00",
        },
    )

    assert response.status_code == 409


def test_get_topup_status(client):
    create_topup(client)

    response = client.get("/api/v1/topups/TOPUP-PAY-001")

    assert response.status_code == 200
    assert response.json()["status"] == "accepted"


def test_unknown_transaction_returns_404(client):
    response = client.get("/api/v1/topups/UNKNOWN")

    assert response.status_code == 404


def test_success_callback_is_processed(client):
    create_topup(client)

    response = client.post(
        "/mock/callbacks",
        json={
            "callback_id": "CB-001",
            "transaction_id": "TOPUP-PAY-001",
            "status": "success",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "processed"
    assert response.json()["payment_status"] == "success"


def test_duplicate_callback_is_ignored(client):
    create_topup(client)

    payload = {
        "callback_id": "CB-002",
        "transaction_id": "TOPUP-PAY-001",
        "status": "success",
    }

    first = client.post("/mock/callbacks", json=payload)
    second = client.post("/mock/callbacks", json=payload)

    assert first.status_code == 200
    assert first.json()["status"] == "processed"
    assert second.status_code == 200
    assert second.json()["status"] == "duplicate_ignored"


def test_callback_with_invalid_status_is_rejected(client):
    create_topup(client)

    response = client.post(
        "/mock/callbacks",
        json={
            "callback_id": "CB-003",
            "transaction_id": "TOPUP-PAY-001",
            "status": "pending",
        },
    )

    assert response.status_code == 400


def test_callback_with_unknown_transaction_returns_404(client):
    response = client.post(
        "/mock/callbacks",
        json={
            "callback_id": "CB-004",
            "transaction_id": "UNKNOWN",
            "status": "success",
        },
    )

    assert response.status_code == 404
