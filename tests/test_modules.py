
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.biller_catalog.repository import BillerRepository
from app.modules.biller_catalog.service import BillerCatalogService
from app.modules.fees.service import FeeService
from app.modules.fraud.service import FraudService
from app.modules.idempotency.service import IdempotencyService


def test_biller_catalog_create_biller_and_service(db):
    service = BillerCatalogService()

    biller = service.create_biller(db, {
        "name": "Test Biller",
        "code": "TEST_BILLER",
        "protocol": "default"
    })

    assert biller.name == "Test Biller"

    created_service = service.create_service(db, biller.id, {
        "name": "Electricity",
        "required_fields": ["meter_number"],
        "min_amount": Decimal(5),
        "max_amount": Decimal(10000)
    })

    assert created_service.name == "Electricity"


def test_fee_calculation(db):
    service = FeeService()

    result = service.calculate_fee(db, "mobile", Decimal(100))

    assert result["fee_amount"] == Decimal("1.50")
    assert result["total_amount"] == Decimal("101.50")


def test_fraud_allows_valid_payment():
    service = FraudService()

    allowed, _message = service.check_payment(
        1001, Decimal(100), "basic"
    )

    assert allowed is True


def test_fraud_blocks_sixth_attempt():
    service = FraudService()

    results = [
        service.check_payment(1002, Decimal(100), "basic")
        for _ in range(6)
    ]

    assert results[0][0] is True
    assert results[5][0] is False


def test_idempotency_duplicate_request():
    service = IdempotencyService()

    first = service.process_request(
        1003, "TEST-KEY", {"amount": 100}
    )

    second = service.process_request(
        1003, "TEST-KEY", {"amount": 100}
    )

    assert first["status"] == "created"
    assert second["status"] == "duplicate"
    assert first["result"] == second["result"]


def test_idempotency_conflict():
    service = IdempotencyService()

    service.process_request(
        1004, "TEST-KEY", {"amount": 100}
    )

    result = service.process_request(
        1004, "TEST-KEY", {"amount": 200}
    )

    assert result["status"] == "conflict"


def test_fraud_daily_limit_basic():
    service = FraudService()

    allowed, message = service.check_payment(
        2001,
        Decimal(100),
        "basic",
        daily_total=Decimal(4950)
    )

    assert allowed is False
    assert message == "Daily limit exceeded"


def test_fraud_daily_limit_verified():
    service = FraudService()

    allowed, _message = service.check_payment(
        2002,
        Decimal(100),
        "verified",
        daily_total=Decimal(20000)
    )

    assert allowed is True


def test_fixed_fee(db):
    service = FeeService()

    result = service.calculate_fee(db, "electricity", Decimal(150))

    assert result["fee_amount"] == Decimal("2.50")


def test_internet_fee_boundary(db):
    service = FeeService()

    result_200 = service.calculate_fee(db, "internet", Decimal(200))
    result_201 = service.calculate_fee(db, "internet", Decimal(201))

    assert result_200["fee_amount"] == Decimal("2.00")
    assert result_201["fee_amount"] == Decimal("4.00")


def test_mobile_minimum_fee(db):
    service = FeeService()

    result = service.calculate_fee(db, "mobile", Decimal(20))

    assert result["fee_amount"] == Decimal("1.00")


def test_duplicate_biller_code(db):
    service = BillerCatalogService()

    service.create_biller(db, {
        "name": "Biller One",
        "code": "DUPLICATE_TEST",
        "protocol": "default"
    })

    with pytest.raises(ValueError):
        service.create_biller(db, {
            "name": "Biller Two",
            "code": "DUPLICATE_TEST",
            "protocol": "default"
        })


def test_cannot_add_service_to_disabled_biller(db):
    service = BillerCatalogService()

    biller = service.create_biller(db, {
        "name": "Disabled Biller",
        "code": "DISABLED_TEST",
        "protocol": "default"
    })

    service.update_biller_status(db, biller.id, False)

    with pytest.raises(ValueError):
        service.create_service(db, biller.id, {
            "name": "Electricity",
            "required_fields": ["meter_number"],
            "min_amount": Decimal(5),
            "max_amount": Decimal(10000)
        })


def test_idempotency_key_is_per_user():
    service = IdempotencyService()

    first = service.process_request(
        3001, "SAME-KEY", {"amount": 100}
    )

    second = service.process_request(
        3002, "SAME-KEY", {"amount": 200}
    )

    assert first["status"] == "created"
    assert second["status"] == "created"


def test_create_promotion(db):
    repository = BillerRepository()
    biller = repository.create_biller(db, {
        "name": "Vodafone",
        "code": "VODA",
        "protocol": "default"
    })

    service = FeeService()
    now = datetime.now(UTC)

    promotion = service.create_promotion(
        db,
        biller.id,
        now,
        now + timedelta(days=7)
    )

    assert promotion.biller_id == biller.id
    assert promotion.is_active is True


def test_active_promotion_makes_fee_zero(db):
    repository = BillerRepository()
    biller = repository.create_biller(db, {
        "name": "Vodafone",
        "code": "VODA",
        "protocol": "default"
    })

    service = FeeService()
    now = datetime.now(UTC)

    service.create_promotion(
        db,
        biller.id,
        now - timedelta(days=1),
        now + timedelta(days=7)
    )

    result = service.calculate_fee(
        db,
        "mobile",
        Decimal(100),
        biller.id
    )

    assert result["fee_amount"] == Decimal("0.00")
    assert result["total_amount"] == Decimal(100)


def test_promotion_rejects_unknown_biller(db):
    service = FeeService()
    now = datetime.now(UTC)

    with pytest.raises(ValueError, match="Biller not found"):
        service.create_promotion(
            db,
            999,
            now,
            now + timedelta(days=7)
        )


def test_promotion_rejects_inactive_biller(db):
    repository = BillerRepository()
    biller = repository.create_biller(db, {
        "name": "Inactive Biller",
        "code": "INACTIVE",
        "protocol": "default"
    })
    repository.update_biller_status(db, biller.id, False)

    service = FeeService()
    now = datetime.now(UTC)

    with pytest.raises(ValueError, match="inactive biller"):
        service.create_promotion(
            db,
            biller.id,
            now,
            now + timedelta(days=7)
        )


def test_agent_commission_for_completed_payment(db):
    service = FeeService()

    result = service.calculate_commission(
        db,
        Decimal("10.00"),
        "completed"
    )

    assert result["commission_amount"] == Decimal("4.00")


def test_agent_commission_for_failed_payment(db):
    service = FeeService()

    result = service.calculate_commission(
        db,
        Decimal("10.00"),
        "failed"
    )

    assert result["commission_amount"] == Decimal("0.00")


def test_agent_commission_for_zero_fee(db):
    service = FeeService()

    result = service.calculate_commission(
        db,
        Decimal("0.00"),
        "completed"
    )

    assert result["commission_amount"] == Decimal("0.00")


def test_fraud_manual_block():
    from app.modules.fraud.service import FraudService

    service = FraudService()
    service.block_user("user_1")

    allowed, message = service.check_payment(
        "user_1",
        Decimal(100),
        "basic"
    )

    assert allowed is False
    assert message == "Account is manually blocked"


def test_fraud_manual_unblock():
    from app.modules.fraud.service import FraudService

    service = FraudService()
    service.block_user("user_1")

    result = service.unblock_user("user_1")

    assert result["is_blocked"] is False

    allowed, _message = service.check_payment(
        "user_1",
        Decimal(100),
        "basic"
    )

    assert allowed is True


def test_fraud_block_api():
    client = TestClient(app)
    user_id = 987654

    block_response = client.post(f"/api/v1/fraud/block/{user_id}")

    assert block_response.status_code == 200
    assert block_response.json()["is_blocked"] is True

    check_response = client.post(
        "/api/v1/fraud/check",
        json={
            "user_id": user_id,
            "amount": 100,
            "verification_level": "basic"
        }
    )

    assert check_response.status_code == 200
    assert check_response.json()["allowed"] is False


def test_fraud_unblock_api():
    client = TestClient(app)
    user_id = 987655

    client.post(f"/api/v1/fraud/block/{user_id}")

    unblock_response = client.post(
        f"/api/v1/fraud/unblock/{user_id}"
    )

    assert unblock_response.status_code == 200
    assert unblock_response.json()["is_blocked"] is False

    check_response = client.post(
        "/api/v1/fraud/check",
        json={
            "user_id": user_id,
            "amount": 100,
            "verification_level": "basic"
        }
    )

    assert check_response.status_code == 200
    assert check_response.json()["allowed"] is True

def test_get_services_active_only(db):
    service = BillerCatalogService()

    biller = service.create_biller(db, {
        "name": "Test Biller",
        "code": "TEST_ACTIVE",
        "protocol": "default"
    })

    service.create_service(db, biller.id, {
        "name": "Active Service",
        "required_fields": ["account_number"],
        "min_amount": 5,
        "max_amount": 10000
    })

    disabled_service = service.create_service(db, biller.id, {
        "name": "Disabled Service",
        "required_fields": ["account_number"],
        "min_amount": 5,
        "max_amount": 10000
    })
    service.update_service_status(db, disabled_service.id, False)

    result = service.get_services(db, biller.id, active_only=True)

    assert len(result) == 1
    assert result[0].name == "Active Service"


def test_get_services_include_disabled(db):
    service = BillerCatalogService()

    biller = service.create_biller(db, {
        "name": "Test Biller",
        "code": "TEST_ALL",
        "protocol": "default"
    })

    service.create_service(db, biller.id, {
        "name": "Active Service",
        "required_fields": ["account_number"],
        "min_amount": 5,
        "max_amount": 10000
    })

    disabled_service = service.create_service(db, biller.id, {
        "name": "Disabled Service",
        "required_fields": ["account_number"],
        "min_amount": 5,
        "max_amount": 10000
    })
    service.update_service_status(db, disabled_service.id, False)

    result = service.get_services(db, biller.id, active_only=False)

    assert len(result) == 2


def test_hard_case_8_add_new_biller_without_code_changes():
    client = TestClient(app)

    biller_response = client.post(
        "/api/v1/billers",
        json={
            "name": "New Telecom Biller",
            "code": "HARD_CASE_8_TELECOM",
            "protocol": "default"
        }
    )

    assert biller_response.status_code == 201

    biller = biller_response.json()
    biller_id = biller["id"]

    service_response = client.post(
        f"/api/v1/billers/{biller_id}/services",
        json={
            "name": "Mobile Recharge",
            "required_fields": ["phone_number"],
            "min_amount": 5,
            "max_amount": 1000
        }
    )

    assert service_response.status_code == 201
    assert service_response.json()["name"] == "Mobile Recharge"

    services_response = client.get(
        f"/api/v1/billers/{biller_id}/services"
    )

    assert services_response.status_code == 200
    assert len(services_response.json()) == 1
    assert services_response.json()[0]["name"] == "Mobile Recharge"

def test_duplicate_service_name_in_same_biller(db):
    service = BillerCatalogService()

    biller = service.create_biller(db, {
        "name": "TDD Test Biller",
        "code": "TDD_DUPLICATE_SERVICE",
        "protocol": "default"
    })

    service.create_service(db, biller.id, {
        "name": "Electricity",
        "required_fields": ["meter_number"],
        "min_amount": Decimal(5),
        "max_amount": Decimal(10000)
    })

    with pytest.raises(
        ValueError,
        match="Service name already exists"
    ):
        service.create_service(db, biller.id, {
            "name": "Electricity",
            "required_fields": ["account_number"],
            "min_amount": Decimal(10),
            "max_amount": Decimal(5000)
        })


def test_same_service_name_allowed_for_different_billers(db):
    service = BillerCatalogService()

    biller1 = service.create_biller(db, {
        "name": "First Biller",
        "code": "TDD_BILLER_1",
        "protocol": "default"
    })

    biller2 = service.create_biller(db, {
        "name": "Second Biller",
        "code": "TDD_BILLER_2",
        "protocol": "default"
    })

    service_data = {
        "name": "Electricity",
        "required_fields": ["meter_number"],
        "min_amount": Decimal(5),
        "max_amount": Decimal(10000)
    }

    service.create_service(db, biller1.id, service_data)
    result = service.create_service(db, biller2.id, service_data)

    assert result.name == "Electricity"
    assert result.biller_id == biller2.id

def test_biller_code_is_case_insensitive(db):
    service = BillerCatalogService()

    service.create_biller(db, {
        "name": "Vodafone",
        "code": "VODAFONE",
        "protocol": "default"
    })

    with pytest.raises(
        ValueError,
        match="Biller code already exists"
    ):
        service.create_biller(db, {
            "name": "Vodafone Duplicate",
            "code": "vodafone",
            "protocol": "default"
        })


def test_fraud_block_status_api():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    user_id = 987654

    block_response = client.post(f"/api/v1/fraud/block/{user_id}")
    assert block_response.status_code == 200

    response = client.get(f"/api/v1/fraud/status/{user_id}")

    assert response.status_code == 200
    assert response.json() == {
        "user_id": user_id,
        "is_blocked": True
    }

def test_fraud_block_status_returns_false_for_unblocked_user():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    user_id = 987655

    response = client.get(f"/api/v1/fraud/status/{user_id}")

    assert response.status_code == 200
    assert response.json() == {
        "user_id": user_id,
        "is_blocked": False
    }


def test_hard_case_1_duplicate_request_api():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)

    payload = {
        "user_id": 987001,
        "idempotency_key": "hard-case-1-key",
        "request_body": {
            "biller_id": 1,
            "service_id": 1,
            "amount": 100
        }
    }

    first_response = client.post(
        "/api/v1/idempotency/check",
        json=payload
    )
    second_response = client.post(
        "/api/v1/idempotency/check",
        json=payload
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["status"] == "created"
    assert second_data["status"] == "duplicate"
    assert first_data["result"] == second_data["result"]


def test_hard_case_1_rejects_same_key_with_different_request():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)

    first_payload = {
        "user_id": 987002,
        "idempotency_key": "hard-case-1-conflict",
        "request_body": {"amount": 100}
    }

    second_payload = {
        "user_id": 987002,
        "idempotency_key": "hard-case-1-conflict",
        "request_body": {"amount": 200}
    }

    first_response = client.post(
        "/api/v1/idempotency/check",
        json=first_payload
    )
    second_response = client.post(
        "/api/v1/idempotency/check",
        json=second_payload
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409
