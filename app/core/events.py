from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4


class DomainEvent:
    def __init__(
        self,
        event_type: str,
        producer: str,
        payload: dict,
        correlation_id: str | None = None,
        event_version: int = 1,
    ):
        self.event_id = str(uuid4())
        self.event_type = event_type
        self.event_version = event_version
        self.occurred_at = datetime.now(timezone.utc)
        self.producer = producer
        self.correlation_id = correlation_id
        self.payload = payload

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "event_version": self.event_version,
            "occurred_at": self.occurred_at.isoformat(),
            "producer": self.producer,
            "correlation_id": self.correlation_id,
            "payload": self.payload,
        }


def build_payment_event(
    event_type: str,
    payment_ref: str,
    user_id: int,
    biller_code: str,
    amount: Decimal | str,
    fee_amount: Decimal | str,
    commission_amount: Decimal | str,
    status: str,
    agent_id: int | None = None,
    producer: str = "payment_processing",
) -> DomainEvent:
    payload = {
        "payment_ref": payment_ref,
        "user_id": user_id,
        "agent_id": agent_id,
        "biller_code": biller_code,
        "amount": f"{Decimal(str(amount)):.2f}",
        "fee_amount": f"{Decimal(str(fee_amount)):.2f}",
        "commission_amount": f"{Decimal(str(commission_amount)):.2f}",
        "status": status,
    }
    return DomainEvent(
        event_type=event_type,
        producer=producer,
        correlation_id=payment_ref,
        payload=payload,
    )


class EventBus:
    def __init__(self):
        self._handlers: dict[str, list[Callable]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: Callable):
        self._handlers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> list:
        results = []
        for handler in self._handlers.get(event.event_type, []):
            results.append(handler(event))
        return results


event_bus = EventBus()
