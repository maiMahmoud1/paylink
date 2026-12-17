from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import engine, get_db
from app.main import app
from app.modules.biller_catalog.repository import BillerRepository
from app.modules.biller_catalog.service import BillerCatalogService
from app.modules.fees.service import FeeService
from app.modules.fraud.service import FraudService
from app.modules.idempotency.service import IdempotencyService


@pytest.fixture()
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    TestingSession = sessionmaker(bind=connection)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_biller_catalog_create_biller_and_service(db_session):
    service = BillerCatalogService()

    biller = service.create_biller(
        db_session,
        {
            "name": "Test Biller",
            "code": "TEST_BILLER",
            "protocol": "default",
        },
    )

    assert biller.name == "Test Biller"

    created_service = service.create_service(
        db_session,
        biller.id,
        {
            "name": "Electricity",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000"),
        },
    )

    assert created_service.name == "Electricity"


def test_fee_calculation(db_session):
    service = FeeService()

    result = service.calculate_fee("mobile", Decimal("100"), db=db_session)

    assert result["fee_amount"] == Decimal("1.50")
    assert result["total_amount"] == Decimal("101.50")


def test_fraud_allows_valid_payment(db_session):
    service = FraudService()

    allowed, _message = service.check_payment(
        db=db_session,
        user_id=1001,
        amount=Decimal("100"),
        verification_level="basic",
        daily_total=Decimal("0"),
    )

    assert allowed is True


def test_fraud_blocks_sixth_attempt(db_session):
    service = FraudService()

    results = [
        service.check_payment(
            db=db_session,
            user_id=1002,
            amount=Decimal("100"),
            verification_level="basic",
            daily_total=Decimal("0"),
        )
        for _ in range(6)
    ]

    assert results[0][0] is True
    assert results[5][0] is False


def test_idempotency_duplicate_request(db_session):
    service = IdempotencyService()

    first = service.process_request(db_session, 1003, "TEST-KEY", {"amount": 100})
    second = service.process_request(db_session, 1003, "TEST-KEY", {"amount": 100})

    assert first["status"] == "created"
    assert second["status"] == "duplicate"
    assert first["result"] == second["result"]


def test_idempotency_conflict(db_session):
    service = IdempotencyService()

    service.process_request(db_session, 1004, "TEST-KEY", {"amount": 100})
    result = service.process_request(db_session, 1004, "TEST-KEY", {"amount": 200})

    assert result["status"] == "conflict"


def test_fraud_daily_limit_basic(db_session):
    service = FraudService()

    allowed, message = service.check_payment(
        db=db_session,
        user_id=2001,
        amount=Decimal("100"),
        verification_level="basic",
        daily_total=Decimal("4950"),
    )

    assert allowed is False
    assert message == "Daily limit exceeded"


def test_fraud_daily_limit_verified(db_session):
    service = FraudService()

    allowed, _message = service.check_payment(
        db=db_session,
        user_id=2002,
        amount=Decimal("100"),
        verification_level="verified",
        daily_total=Decimal("20000"),
    )

    assert allowed is True


def test_fixed_fee(db_session):
    service = FeeService()

    result = service.calculate_fee("electricity", Decimal("150"), db=db_session)

    assert result["fee_amount"] == Decimal("2.50")


def test_internet_fee_boundary(db_session):
    service = FeeService()

    result_200 = service.calculate_fee("internet", Decimal("200"), db=db_session)
    result_201 = service.calculate_fee("internet", Decimal("201"), db=db_session)

    assert result_200["fee_amount"] == Decimal("2.00")
    assert result_201["fee_amount"] == Decimal("4.00")


def test_mobile_minimum_fee(db_session):
    service = FeeService()

    result = service.calculate_fee("mobile", Decimal("20"), db=db_session)

    assert result["fee_amount"] == Decimal("1.00")


def test_duplicate_biller_code(db_session):
    service = BillerCatalogService()

    service.create_biller(
        db_session,
        {
            "name": "Biller One",
            "code": "DUPLICATE_TEST",
            "protocol": "default",
        },
    )

    with pytest.raises(ValueError):
        service.create_biller(
            db_session,
            {
                "name": "Biller Two",
                "code": "DUPLICATE_TEST",
                "protocol": "default",
            },
        )


def test_cannot_add_service_to_disabled_biller(db_session):
    service = BillerCatalogService()

    biller = service.create_biller(
        db_session,
        {
            "name": "Disabled Biller",
            "code": "DISABLED_TEST",
            "protocol": "default",
        },
    )

    service.update_biller_status(db_session, biller.id, False)

    with pytest.raises(ValueError):
        service.create_service(
            db_session,
            biller.id,
            {
                "name": "Electricity",
                "required_fields": ["meter_number"],
                "min_amount": Decimal("5"),
                "max_amount": Decimal("10000"),
            },
        )


def test_idempotency_key_is_per_user(db_session):
    service = IdempotencyService()

    first = service.process_request(db_session, 3001, "SAME-KEY", {"amount": 100})
    second = service.process_request(db_session, 3002, "SAME-KEY", {"amount": 200})

    assert first["status"] == "created"
    assert second["status"] == "created"


def test_create_promotion(db_session):
    repository = BillerRepository()
    biller = repository.create_biller(
        db_session,
        {
            "name": "Vodafone",
            "code": "VODA",
            "protocol": "default",
        },
    )

    service = FeeService()
    now = datetime.now(UTC)

    promotion = service.create_promotion(
        db_session,
        biller.id,
        now,
        now + timedelta(days=7),
    )

    assert promotion.biller_id == biller.id
    assert promotion.is_active is True


def test_active_promotion_makes_fee_zero(db_session):
    repository = BillerRepository()
    biller = repository.create_biller(
        db_session,
        {
            "name": "Vodafone",
            "code": "VODA_PROMO",
            "protocol": "default",
        },
    )

    service = FeeService()
    now = datetime.now(UTC)

    service.create_promotion(
        db_session,
        biller.id,
        now - timedelta(days=1),
        now + timedelta(days=7),
    )

    result = service.calculate_fee(
        "mobile",
        Decimal("100"),
        biller_id=biller.id,
        db=db_session,
    )

    assert result["fee_amount"] == Decimal("0.00")
    assert result["total_amount"] == Decimal("100")


def test_promotion_rejects_unknown_biller(db_session):
    service = FeeService()
    now = datetime.now(UTC)

    with pytest.raises(ValueError, match="Biller not found"):
        service.create_promotion(
            db_session,
            999999,
            now,
            now + timedelta(days=7),
        )


def test_promotion_rejects_inactive_biller(db_session):
    repository = BillerRepository()
    biller = repository.create_biller(
        db_session,
        {
            "name": "Inactive Biller",
            "code": "INACTIVE",
            "protocol": "default",
        },
    )
    repository.update_biller_status(db_session, biller.id, False)

    service = FeeService()
    now = datetime.now(UTC)

    with pytest.raises(ValueError, match="inactive biller"):
        service.create_promotion(
            db_session,
            biller.id,
            now,
            now + timedelta(days=7),
        )


def test_agent_commission_for_completed_payment():
    service = FeeService()

    result = service.calculate_commission(Decimal("10.00"), "completed")

    assert result["commission_amount"] == Decimal("4.00")


def test_agent_commission_for_failed_payment():
    service = FeeService()

    result = service.calculate_commission(Decimal("10.00"), "failed")

    assert result["commission_amount"] == Decimal("0.00")


def test_agent_commission_for_zero_fee():
    service = FeeService()

    result = service.calculate_commission(Decimal("0.00"), "completed")

    assert result["commission_amount"] == Decimal("0.00")


def test_fraud_manual_block(db_session):
    service = FraudService()
    service.block_user(db_session, 1010)

    allowed, message = service.check_payment(
        db=db_session,
        user_id=1010,
        amount=Decimal("100"),
        verification_level="basic",
        daily_total=Decimal("0"),
    )

    assert allowed is False
    assert message == "Account is blocked"


def test_fraud_manual_unblock(db_session):
    service = FraudService()
    service.block_user(db_session, 1011)

    result = service.unblock_user(db_session, 1011)

    assert result.is_active is False

    allowed, _message = service.check_payment(
        db=db_session,
        user_id=1011,
        amount=Decimal("100"),
        verification_level="basic",
        daily_total=Decimal("0"),
    )

    assert allowed is True


def test_fraud_block_api(client):
    user_id = 987654

    block_response = client.post(f"/fraud/block/{user_id}")

    assert block_response.status_code == 200
    assert block_response.json()["is_active"] is True

    status_response = client.get(f"/fraud/status/{user_id}")

    assert status_response.status_code == 200
    assert status_response.json()["is_blocked"] is True


def test_fraud_unblock_api(client):
    user_id = 987655

    client.post(f"/fraud/block/{user_id}")
    unblock_response = client.post(f"/fraud/unblock/{user_id}")

    assert unblock_response.status_code == 200
    assert unblock_response.json()["is_active"] is False

    status_response = client.get(f"/fraud/status/{user_id}")

    assert status_response.status_code == 200
    assert status_response.json()["is_blocked"] is False


def test_get_services_active_only(db_session):
    service = BillerCatalogService()

    biller = service.create_biller(
        db_session,
        {
            "name": "Test Biller",
            "code": "TEST_ACTIVE",
            "protocol": "default",
        },
    )

    service.create_service(
        db_session,
        biller.id,
        {
            "name": "Active Service",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000"),
        },
    )

    disabled_service = service.create_service(
        db_session,
        biller.id,
        {
            "name": "Disabled Service",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000"),
        },
    )
    service.update_service_status(db_session, disabled_service.id, False)

    result = service.get_services(db_session, biller.id, active_only=True)

    assert len(result) == 1
    assert result[0].name == "Active Service"


def test_get_services_include_disabled(db_session):
    service = BillerCatalogService()

    biller = service.create_biller(
        db_session,
        {
            "name": "Test Biller",
            "code": "TEST_ALL",
            "protocol": "default",
        },
    )

    service.create_service(
        db_session,
        biller.id,
        {
            "name": "Active Service",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000"),
        },
    )

    disabled_service = service.create_service(
        db_session,
        biller.id,
        {
            "name": "Disabled Service",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000"),
        },
    )
    service.update_service_status(db_session, disabled_service.id, False)

    result = service.get_services(db_session, biller.id, active_only=False)

    assert len(result) == 2


def test_hard_case_8_add_new_biller_without_code_changes(client):
    biller_response = client.post(
        "/billers",
        json={
            "name": "New Telecom Biller",
            "code": "HARD_CASE_8_TELECOM",
            "protocol": "default",
        },
    )

    assert biller_response.status_code == 201

    biller = biller_response.json()
    biller_id = biller["id"]

    service_response = client.post(
        f"/billers/{biller_id}/services",
        json={
            "name": "Mobile Recharge",
            "required_fields": ["phone_number"],
            "min_amount": 5,
            "max_amount": 1000,
        },
    )

    assert service_response.status_code == 201
    assert service_response.json()["name"] == "Mobile Recharge"

    services_response = client.get(f"/billers/{biller_id}/services")

    assert services_response.status_code == 200
    assert len(services_response.json()) == 1
    assert services_response.json()[0]["name"] == "Mobile Recharge"


def test_duplicate_service_name_in_same_biller(db_session):
    service = BillerCatalogService()

    biller = service.create_biller(
        db_session,
        {
            "name": "TDD Test Biller",
            "code": "TDD_DUPLICATE_SERVICE",
            "protocol": "default",
        },
    )

    service.create_service(
        db_session,
        biller.id,
        {
            "name": "Electricity",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000"),
        },
    )

    with pytest.raises(ValueError, match="Service name already exists"):
        service.create_service(
            db_session,
            biller.id,
            {
                "name": "Electricity",
                "required_fields": ["account_number"],
                "min_amount": Decimal("10"),
                "max_amount": Decimal("5000"),
            },
        )


def test_same_service_name_allowed_for_different_billers(db_session):
    service = BillerCatalogService()

    biller1 = service.create_biller(
        db_session,
        {
            "name": "First Biller",
            "code": "TDD_BILLER_1",
            "protocol": "default",
        },
    )

    biller2 = service.create_biller(
        db_session,
        {
            "name": "Second Biller",
            "code": "TDD_BILLER_2",
            "protocol": "default",
        },
    )

    service_data = {
        "name": "Electricity",
        "required_fields": ["meter_number"],
        "min_amount": Decimal("5"),
        "max_amount": Decimal("10000"),
    }

    service.create_service(db_session, biller1.id, service_data)
    result = service.create_service(db_session, biller2.id, service_data)

    assert result.name == "Electricity"
    assert result.biller_id == biller2.id


def test_biller_code_is_case_insensitive(db_session):
    service = BillerCatalogService()

    service.create_biller(
        db_session,
        {
            "name": "Vodafone",
            "code": "VODAFONE",
            "protocol": "default",
        },
    )

    with pytest.raises(ValueError, match="Biller code already exists"):
        service.create_biller(
            db_session,
            {
                "name": "Vodafone Duplicate",
                "code": "vodafone",
                "protocol": "default",
            },
        )


def test_fraud_block_status_api(client):
    user_id = 987654

    block_response = client.post(f"/fraud/block/{user_id}")
    assert block_response.status_code == 200

    response = client.get(f"/fraud/status/{user_id}")

    assert response.status_code == 200
    assert response.json() == {
        "user_id": user_id,
        "is_blocked": True,
    }


def test_fraud_block_status_returns_false_for_unblocked_user(client):
    user_id = 987655

    response = client.get(f"/fraud/status/{user_id}")

    assert response.status_code == 200
    assert response.json() == {
        "user_id": user_id,
        "is_blocked": False,
    }


def test_hard_case_1_duplicate_request_api(client):
    payload = {
        "user_id": 987001,
        "idempotency_key": "hard-case-1-key",
        "request_body": {
            "biller_id": 1,
            "service_id": 1,
            "amount": 100,
        },
    }

    first_response = client.post("/idempotency/check", json=payload)
    second_response = client.post("/idempotency/check", json=payload)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["status"] == "created"
    assert second_data["status"] == "duplicate"
    assert first_data["result"] == second_data["result"]


def test_hard_case_1_rejects_same_key_with_different_request(client):
    first_payload = {
        "user_id": 987002,
        "idempotency_key": "hard-case-1-conflict",
        "request_body": {"amount": 100},
    }

    second_payload = {
        "user_id": 987002,
        "idempotency_key": "hard-case-1-conflict",
        "request_body": {"amount": 200},
    }

    first_response = client.post("/idempotency/check", json=first_payload)
    second_response = client.post("/idempotency/check", json=second_payload)

    assert first_response.status_code == 200
    assert second_response.status_code == 409
