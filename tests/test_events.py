
from decimal import Decimal

from app.core.events import DomainEvent, EventBus


def test_event_contains_standard_envelope():
    event = DomainEvent(
        event_type="BillerCreated",
        producer="biller_catalog",
        payload={"biller_id": 1}
    )

    data = event.to_dict()

    assert data["event_type"] == "BillerCreated"
    assert data["producer"] == "biller_catalog"
    assert data["payload"]["biller_id"] == 1
    assert data["event_id"]
    assert data["occurred_at"]


def test_event_bus_calls_subscribed_handler():
    bus = EventBus()
    received_events = []

    def handler(event):
        received_events.append(event)

    bus.subscribe("BillerCreated", handler)

    event = DomainEvent(
        event_type="BillerCreated",
        producer="biller_catalog",
        payload={"biller_id": 10}
    )

    bus.publish(event)

    assert len(received_events) == 1
    assert received_events[0] is event


def test_event_bus_does_not_call_unrelated_handlers():
    bus = EventBus()
    received_events = []

    bus.subscribe(
        "PaymentCompleted",
        lambda event: received_events.append(event)
    )

    event = DomainEvent(
        event_type="BillerCreated",
        producer="biller_catalog",
        payload={"biller_id": 10}
    )

    bus.publish(event)

    assert received_events == []


def test_creating_biller_publishes_biller_created_event(db):
    from app.core.events import event_bus
    from app.modules.biller_catalog.service import BillerCatalogService

    service = BillerCatalogService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("BillerCreated", handler)
    try:
        biller = service.create_biller(db, {
            "name": "Event Test Electricity",
            "code": "EVENT-ELEC"
        })
    finally:
        event_bus._handlers["BillerCreated"].remove(handler)

    assert len(received_events) == 1
    event = received_events[0]
    assert event.event_type == "BillerCreated"
    assert event.producer == "biller_catalog"
    assert event.payload["biller_id"] == biller.id
    assert event.payload["name"] == biller.name
    assert event.payload["code"] == biller.code

def test_updating_biller_status_publishes_event(db):
    from app.core.events import event_bus
    from app.modules.biller_catalog.service import BillerCatalogService

    service = BillerCatalogService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("BillerStatusChanged", handler)
    try:
        biller = service.create_biller(db, {
            "name": "Status Test Biller",
            "code": "STATUS-TEST"
        })
        service.update_biller_status(db, biller.id, False)
    finally:
        event_bus._handlers["BillerStatusChanged"].remove(handler)

    assert len(received_events) == 1
    event = received_events[0]
    assert event.event_type == "BillerStatusChanged"
    assert event.payload["biller_id"] == biller.id
    assert event.payload["is_active"] is False

def test_creating_service_publishes_service_created_event(db):
    from app.core.events import event_bus
    from app.modules.biller_catalog.service import BillerCatalogService

    service = BillerCatalogService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("ServiceCreated", handler)
    try:
        biller = service.create_biller(db, {
            "name": "Service Test Biller",
            "code": "SERVICE-TEST"
        })
        created_service = service.create_service(
            db,
            biller.id,
            {
                "name": "Electricity",
                "required_fields": ["account_number"],
                "min_amount": 5,
                "max_amount": 10000
            }
        )
    finally:
        event_bus._handlers["ServiceCreated"].remove(handler)

    assert len(received_events) == 1
    event = received_events[0]
    assert event.event_type == "ServiceCreated"
    assert event.payload["service_id"] == created_service.id
    assert event.payload["biller_id"] == biller.id
    assert event.payload["name"] == "Electricity"

def test_creating_promotion_publishes_event(db):
    from datetime import UTC, datetime, timedelta

    from app.core.events import event_bus
    from app.modules.biller_catalog.service import BillerCatalogService
    from app.modules.fees.service import FeeService

    catalog = BillerCatalogService()
    biller = catalog.create_biller(db, {
        "name": "Promotion Test Biller",
        "code": "PROMO-TEST"
    })

    service = FeeService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("PromotionCreated", handler)
    try:
        starts_at = datetime.now(UTC)
        ends_at = starts_at + timedelta(days=7)
        promotion = service.create_promotion(db, biller.id, starts_at, ends_at)
    finally:
        event_bus._handlers["PromotionCreated"].remove(handler)

    assert len(received_events) == 1
    event = received_events[0]
    assert event.event_type == "PromotionCreated"
    assert event.producer == "fees"
    assert event.payload["promotion_id"] == promotion.id
    assert event.payload["biller_id"] == biller.id
def test_manual_block_publishes_account_blocked_event():
    from app.core.events import event_bus
    from app.modules.fraud.service import FraudService

    service = FraudService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("AccountBlocked", handler)

    try:
        service.block_user(101)
    finally:
        event_bus._handlers["AccountBlocked"].remove(handler)

    assert len(received_events) == 1
    assert received_events[0].event_type == "AccountBlocked"
    assert received_events[0].producer == "fraud"
    assert received_events[0].payload["user_id"] == 101


def test_manual_unblock_publishes_account_unblocked_event():
    from app.core.events import event_bus
    from app.modules.fraud.service import FraudService

    service = FraudService()
    service.block_user(102)

    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("AccountUnblocked", handler)

    try:
        service.unblock_user(102)
    finally:
        event_bus._handlers["AccountUnblocked"].remove(handler)

    assert len(received_events) == 1
    assert received_events[0].event_type == "AccountUnblocked"
    assert received_events[0].producer == "fraud"
    assert received_events[0].payload["user_id"] == 102


def test_rejected_payment_publishes_fraud_check_rejected_event():
    from app.core.events import event_bus
    from app.modules.fraud.service import FraudService

    service = FraudService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("FraudCheckRejected", handler)

    try:
        allowed, _message = service.check_payment(
            user_id=103,
            amount=Decimal(20000),
            verification_level="basic"
        )
    finally:
        event_bus._handlers["FraudCheckRejected"].remove(handler)

    assert allowed is False
    assert len(received_events) == 1
    assert received_events[0].event_type == "FraudCheckRejected"
    assert received_events[0].producer == "fraud"
    assert received_events[0].payload["user_id"] == 103


def test_payment_completed_event_calculates_agent_commission():
    from app.core.events import DomainEvent
    from app.modules.fees.service import FeeService

    service = FeeService()

    event = DomainEvent(
        event_type="PaymentCompleted",
        producer="payment_processing",
        payload={
            "payment_ref": "2001",
            "user_id": 501,
            "agent_id": 20,
            "fee_amount": "10.00",
            "commission_rate": "0.40"
        }
    )

    result = service.handle_payment_event(event)

    assert result["commission_amount"] == Decimal("4.00")
    assert result["agent_id"] == 20
    assert result["status"] == "Completed"


def test_payment_failed_event_does_not_award_commission():
    from app.core.events import DomainEvent
    from app.modules.fees.service import FeeService

    service = FeeService()

    event = DomainEvent(
        event_type="PaymentFailed",
        producer="payment_processing",
        payload={
            "payment_ref": "2002",
            "user_id": 502,
            "agent_id": 21
        }
    )

    result = service.handle_payment_event(event)

    assert result["commission_amount"] == Decimal("0.00")
    assert result["status"] == "Failed"


def test_duplicate_payment_event_does_not_calculate_commission_twice():
    from app.core.events import DomainEvent
    from app.modules.fees.service import FeeService

    service = FeeService()

    event = DomainEvent(
        event_type="PaymentCompleted",
        producer="payment_processing",
        payload={
            "payment_ref": "2003",
            "user_id": 503,
            "agent_id": 22,
            "fee_amount": "10.00",
            "commission_rate": "0.40"
        }
    )

    first_result = service.handle_payment_event(event)
    second_result = service.handle_payment_event(event)

    assert first_result is second_result
    assert len(service.processed_payments) == 1
    assert second_result["commission_amount"] == Decimal("4.00")


def test_updating_service_status_publishes_event(db):
    from app.core.events import event_bus
    from app.modules.biller_catalog.service import BillerCatalogService

    service = BillerCatalogService()
    received_events = []

    def handler(event):
        received_events.append(event)

    event_bus.subscribe("ServiceStatusChanged", handler)
    try:
        biller = service.create_biller(db, {
            "name": "Service Status Test",
            "code": "SERVICE-STATUS"
        })
        created_service = service.create_service(
            db,
            biller.id,
            {
                "name": "Water",
                "required_fields": ["account_number"],
                "min_amount": 5,
                "max_amount": 10000
            }
        )
        service.update_service_status(db, created_service.id, False)
    finally:
        event_bus._handlers["ServiceStatusChanged"].remove(handler)

    assert len(received_events) == 1
    event = received_events[0]
    assert event.event_type == "ServiceStatusChanged"
    assert event.payload["service_id"] == created_service.id
    assert event.payload["biller_id"] == biller.id
    assert event.payload["is_active"] is False