
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.events import DomainEvent, event_bus
from app.modules.fraud.rules import AmountLimitRule, DailyLimitRule


class FraudService:
    def __init__(self):
        self.rules = [
            AmountLimitRule(),
            DailyLimitRule()
        ]

        self.attempts = defaultdict(deque)
        self.blocked_until = {}
        self.manually_blocked_users = set()

    def _publish_event(self, event_type, user_id, reason):
        event_bus.publish(
            DomainEvent(
                event_type=event_type,
                producer="fraud",
                payload={
                    "user_id": user_id,
                    "reason": reason
                }
            )
        )

    def block_user(self, user_id):
        if user_id not in self.manually_blocked_users:
            self.manually_blocked_users.add(user_id)
            self._publish_event(
                "AccountBlocked",
                user_id,
                "Manual account block"
            )

        return {
            "user_id": user_id,
            "is_blocked": True,
            "message": "Account manually blocked"
        }

    def unblock_user(self, user_id):
        if user_id not in self.manually_blocked_users:
            return {
                "user_id": user_id,
                "is_blocked": False,
                "message": "Account is not manually blocked"
            }

        self.manually_blocked_users.remove(user_id)

        self._publish_event(
            "AccountUnblocked",
            user_id,
            "Manual account unblock"
        )

        return {
            "user_id": user_id,
            "is_blocked": False,
            "message": "Account manually unblocked"
        }

    def _reject_payment(self, user_id, reason):
        self._publish_event(
            "FraudCheckRejected",
            user_id,
            reason
        )
        return False, reason

    def check_payment(
        self,
        user_id,
        amount,
        verification_level,
        daily_total=Decimal(0)
    ):
        if user_id in self.manually_blocked_users:
            return self._reject_payment(
                user_id,
                "Account is manually blocked"
            )

        now = datetime.now(UTC)

        blocked_time = self.blocked_until.get(user_id)

        if blocked_time and now < blocked_time:
            return self._reject_payment(
                user_id,
                "Account is temporarily blocked"
            )

        if blocked_time and now >= blocked_time:
            del self.blocked_until[user_id]

        user_attempts = self.attempts[user_id]

        while user_attempts and now - user_attempts[0] > timedelta(seconds=60):
            user_attempts.popleft()

        user_attempts.append(now)

        if len(user_attempts) > 5:
            reason = "Too many attempts. Account blocked for 10 minutes"

            self.blocked_until[user_id] = now + timedelta(minutes=10)

            self._publish_event(
                "AccountBlocked",
                user_id,
                reason
            )

            return self._reject_payment(user_id, reason)

        for rule in self.rules:
            allowed, message = rule.check(
                user_id,
                Decimal(amount),
                verification_level,
                Decimal(daily_total)
            )

            if not allowed:
                return self._reject_payment(user_id, message)

        return True, "Payment passed fraud checks"

    def get_block_status(self, user_id):
        now = datetime.now(UTC)

        if user_id in self.manually_blocked_users:
            return True

        blocked_time = self.blocked_until.get(user_id)

        if blocked_time and now < blocked_time:
            return True

        if blocked_time and now >= blocked_time:
            del self.blocked_until[user_id]

        return False


fraud_service = FraudService()
