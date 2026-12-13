
from decimal import Decimal
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from app.modules.fraud.rules import (
    AmountLimitRule,
    DailyLimitRule
)


class FraudService:
    def __init__(self):
        self.rules = [
            AmountLimitRule(),
            DailyLimitRule()
        ]

        self.attempts = defaultdict(deque)
        self.blocked_until = {}

    def check_payment(
        self,
        user_id,
        amount,
        verification_level,
        daily_total=Decimal("0")
    ):
        now = datetime.now(timezone.utc)

        blocked_time = self.blocked_until.get(user_id)

        if blocked_time and now < blocked_time:
            return False, "Account is temporarily blocked"

        if blocked_time and now >= blocked_time:
            del self.blocked_until[user_id]

        user_attempts = self.attempts[user_id]

        while user_attempts and now - user_attempts[0] > timedelta(seconds=60):
            user_attempts.popleft()

        user_attempts.append(now)

        if len(user_attempts) > 5:
            self.blocked_until[user_id] = now + timedelta(minutes=10)
            return False, "Too many attempts. Account blocked for 10 minutes"

        for rule in self.rules:
            allowed, message = rule.check(
                user_id,
                Decimal(amount),
                verification_level,
                Decimal(daily_total)
            )

            if not allowed:
                return False, message

        return True, "Payment passed fraud checks"


fraud_service = FraudService()
