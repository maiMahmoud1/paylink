
import pytest
from fastapi.testclient import TestClient

from app.api.topupnet_callbacks import reset_callbacks
from app.main import app


@pytest.fixture
def client():
    reset_callbacks()
    with TestClient(app) as test_client:
        yield test_client


def test_success_callback_is_received(client):
    response = client.post(
        "/api/v1/webhooks/topupnet",
        json={
            "callback_id": "CB-101",
            "transaction_id": "TOPUP-101",
            "status": "success",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "received"


def test_failed_callback_is_received(client):
    response = client.post(
        "/api/v1/webhooks/topupnet",
        json={
            "callback_id": "CB-102",
            "transaction_id": "TOPUP-102",
            "status": "failed",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "received"


def test_duplicate_callback_is_ignored(client):
    payload = {
        "callback_id": "CB-103",
        "transaction_id": "TOPUP-103",
        "status": "success",
    }

    first = client.post("/api/v1/webhooks/topupnet", json=payload)
    second = client.post("/api/v1/webhooks/topupnet", json=payload)

    assert first.status_code == 200
    assert first.json()["status"] == "received"
    assert second.status_code == 200
    assert second.json()["status"] == "duplicate_ignored"


def test_callback_id_reused_with_different_data_returns_conflict(client):
    first = client.post(
        "/api/v1/webhooks/topupnet",
        json={
            "callback_id": "CB-104",
            "transaction_id": "TOPUP-104",
            "status": "success",
        },
    )

    second = client.post(
        "/api/v1/webhooks/topupnet",
        json={
            "callback_id": "CB-104",
            "transaction_id": "TOPUP-104",
            "status": "failed",
        },
    )

    assert first.status_code == 200
    assert second.status_code == 409


def test_invalid_callback_status_is_rejected(client):
    response = client.post(
        "/api/v1/webhooks/topupnet",
        json={
            "callback_id": "CB-105",
            "transaction_id": "TOPUP-105",
            "status": "pending",
        },
    )

    assert response.status_code == 422


def test_missing_callback_fields_are_rejected(client):
    response = client.post(
        "/api/v1/webhooks/topupnet",
        json={
            "callback_id": "CB-106",
        },
    )

    assert response.status_code == 422
