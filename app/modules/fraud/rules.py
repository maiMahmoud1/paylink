
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import ClassVar


class FraudRule(ABC):

    @abstractmethod
    def check(self, user_id, amount, verification_level, daily_total):
        pass


class AmountLimitRule(FraudRule):

    def check(self, user_id, amount, verification_level, daily_total):
        if amount < Decimal(5) or amount > Decimal(10000):
            return False, "Amount must be between 5 and 10000 EGP"

        return True, "Amount is valid"


class DailyLimitRule(FraudRule):

    DAILY_LIMITS: ClassVar[dict[str, Decimal]] = {
        "basic": Decimal(5000),
        "verified": Decimal(30000)
    }

    def check(self, user_id, amount, verification_level, daily_total):
        limit = self.DAILY_LIMITS.get(verification_level.lower())

        if limit is None:
            return False, "Invalid verification level"

        if daily_total + amount > limit:
            return False, "Daily limit exceeded"

        return True, "Daily limit is valid"
