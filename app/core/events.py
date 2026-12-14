
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import uuid4


class DomainEvent:
    def __init__(
        self,
        event_type: str,
        producer: str,
        payload: dict,
        correlation_id: str | None = None,
        event_version: int = 1
    ):
        self.event_id = str(uuid4())
        self.event_type = event_type
        self.event_version = event_version
        self.occurred_at = datetime.now(UTC)
        self.producer = producer
        self.correlation_id = correlation_id
        self.payload = payload

    def to_dict(self):
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "event_version": self.event_version,
            "occurred_at": self.occurred_at.isoformat(),
            "producer": self.producer,
            "correlation_id": self.correlation_id,
            "payload": self.payload
        }


class EventBus:
    def __init__(self):
        self._handlers = defaultdict(list)

    def subscribe(self, event_type: str, handler: Callable):
        self._handlers[event_type].append(handler)

    def publish(self, event: DomainEvent):
        results = []

        for handler in self._handlers[event.event_type]:
            results.append(handler(event))

        return results


event_bus = EventBus()
