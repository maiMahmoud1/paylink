from dataclasses import dataclass

from app.core.events import DomainEvent


@dataclass
class FakeBillerResponse:
    status: str
    reason: str | None = None


class FakeWallet:
    def __init__(self):
        self.holds: dict[str, dict] = {}
        self.captured_holds: list[str] = []
        self.released_holds: list[str] = []
        self._counter = 0

    def hold_funds(self, user_id: int, amount, payment_ref: str) -> str:
        self._counter += 1
        hold_id = f"HOLD-{self._counter}-{payment_ref}"
        self.holds[hold_id] = {
            "user_id": user_id, "amount": amount,
            "payment_ref": payment_ref, "state": "HELD",
        }
        return hold_id

    def capture_hold(self, hold_id: str) -> None:
        if hold_id in self.holds:
            self.holds[hold_id]["state"] = "CAPTURED"
        self.captured_holds.append(hold_id)

    def release_hold(self, hold_id: str) -> None:
        if hold_id in self.holds:
            self.holds[hold_id]["state"] = "RELEASED"
        self.released_holds.append(hold_id)


class FakeBiller:
    def __init__(self, status: str = "COMPLETED", reason: str | None = None):
        self.status = status
        self.reason = reason
        self.calls: list[dict] = []

    def pay(self, biller_code, amount, payment_ref, bill_reference=None, mobile_number=None):
        self.calls.append({
            "biller_code": biller_code, "amount": amount,
            "payment_ref": payment_ref, "bill_reference": bill_reference,
            "mobile_number": mobile_number,
        })
        return FakeBillerResponse(status=self.status, reason=self.reason)


class FakeEventBus:
    def __init__(self):
        self.published_events: list[dict] = []
        self.subscribers: dict[str, list] = {}

    def subscribe(self, event_type: str, handler) -> None:
        self.subscribers.setdefault(event_type, []).append(handler)

    def publish(self, event) -> None:
        if isinstance(event, DomainEvent):
            payload = event.payload
            event = {
                "eventId": event.event_id,
                "eventType": event.event_type,
                "occurredAt": event.occurred_at.isoformat(),
                "paymentRef": payload["payment_ref"],
                "userId": payload["user_id"],
                "billerCode": payload["biller_code"],
                "amount": payload["amount"],
                "feeAmount": payload["fee_amount"],
                "commissionAmount": payload["commission_amount"],
                "status": payload["status"],
            }
        self.published_events.append(event)
        event_type = event.get("eventType")
        for handler in self.subscribers.get(event_type, []):
            handler(event)


class FakeSmsGateway:
    def __init__(self, fail_attempts: int = 0):
        self.fail_attempts = fail_attempts
        self.attempts = 0
        self.sent_messages: list[dict] = []

    def send_sms(self, user_id: int, message: str) -> bool:
        self.attempts += 1
        if self.attempts <= self.fail_attempts:
            raise ConnectionError("SMS provider unavailable")
        self.sent_messages.append({"user_id": user_id, "message": message})
        return True


class NotificationConsumer:
    def __init__(self, sms_gateway: FakeSmsGateway, max_retries: int = 3):
        self.sms_gateway = sms_gateway
        self.max_retries = max_retries
        self.seen_event_ids: set[str] = set()
        self.records: list[dict] = []

    def handle_event(self, event: dict) -> dict:
        event_id = event["eventId"]
        if event_id in self.seen_event_ids:
            return {"status": "DuplicateIgnored", "eventId": event_id}
        self.seen_event_ids.add(event_id)

        message = (
            f"PayLink [{event['eventType']}] Ref: {event['paymentRef']} "
            f"Amount: {event['amount']} Status: {event['status']}"
        )

        last_error = None
        for _ in range(self.max_retries):
            try:
                self.sms_gateway.send_sms(user_id=event["userId"], message=message)
                record = {"eventId": event_id, "paymentRef": event["paymentRef"], "status": "Sent"}
                self.records.append(record)
                return record
            except (ConnectionError, TimeoutError, OSError, RuntimeError) as exc:
                last_error = str(exc)

        record = {
            "eventId": event_id, "paymentRef": event["paymentRef"],
            "status": "Undelivered", "error": last_error,
        }
        self.records.append(record)
        return record
