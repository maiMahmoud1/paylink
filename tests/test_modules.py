
from decimal import Decimal

from app.modules.biller_catalog.service import BillerCatalogService
from app.modules.fees.service import FeeService
from app.modules.fraud.service import FraudService
from app.modules.idempotency.service import IdempotencyService


def test_biller_catalog_create_biller_and_service():
    service = BillerCatalogService()

    biller = service.create_biller({
        "name": "Test Biller",
        "code": "TEST_BILLER",
        "protocol": "default"
    })

    assert biller["name"] == "Test Biller"

    created_service = service.create_service(biller["id"], {
        "name": "Electricity",
        "required_fields": ["meter_number"],
        "min_amount": Decimal("5"),
        "max_amount": Decimal("10000")
    })

    assert created_service["name"] == "Electricity"


def test_fee_calculation():
    service = FeeService()

    result = service.calculate_fee("mobile", Decimal("100"))

    assert result["fee_amount"] == Decimal("1.50")
    assert result["total_amount"] == Decimal("101.50")


def test_fraud_allows_valid_payment():
    service = FraudService()

    allowed, message = service.check_payment(
        1001, Decimal("100"), "basic"
    )

    assert allowed is True


def test_fraud_blocks_sixth_attempt():
    service = FraudService()

    results = [
        service.check_payment(1002, Decimal("100"), "basic")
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
        Decimal("100"),
        "basic",
        daily_total=Decimal("4950")
    )

    assert allowed is False
    assert message == "Daily limit exceeded"


def test_fraud_daily_limit_verified():
    service = FraudService()

    allowed, message = service.check_payment(
        2002,
        Decimal("100"),
        "verified",
        daily_total=Decimal("20000")
    )

    assert allowed is True

def test_fixed_fee():
    service = FeeService()

    result = service.calculate_fee("electricity", Decimal("150"))

    assert result["fee_amount"] == Decimal("2.50")


def test_internet_fee_boundary():
    service = FeeService()

    result_200 = service.calculate_fee("internet", Decimal("200"))
    result_201 = service.calculate_fee("internet", Decimal("201"))

    assert result_200["fee_amount"] == Decimal("2.00")
    assert result_201["fee_amount"] == Decimal("4.00")


def test_mobile_minimum_fee():
    service = FeeService()

    result = service.calculate_fee("mobile", Decimal("20"))

    assert result["fee_amount"] == Decimal("1.00")

def test_duplicate_biller_code():
    service = BillerCatalogService()

    service.create_biller({
        "name": "Biller One",
        "code": "DUPLICATE_TEST",
        "protocol": "default"
    })

    try:
        service.create_biller({
            "name": "Biller Two",
            "code": "DUPLICATE_TEST",
            "protocol": "default"
        })
        assert False, "Duplicate biller code should be rejected"
    except ValueError:
        assert True


def test_cannot_add_service_to_disabled_biller():
    service = BillerCatalogService()

    biller = service.create_biller({
        "name": "Disabled Biller",
        "code": "DISABLED_TEST",
        "protocol": "default"
    })

    service.update_biller_status(biller["id"], False)

    try:
        service.create_service(biller["id"], {
            "name": "Electricity",
            "required_fields": ["meter_number"],
            "min_amount": Decimal("5"),
            "max_amount": Decimal("10000")
        })
        assert False, "Service creation should be rejected"
    except ValueError:
        assert True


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