
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import ClassVar


class FraudRule(ABC):

    @abstractmethod
    def check(
        self,
        user_id: int,
        amount: Decimal,
        verification_level: str,
        daily_total: Decimal,
    ) -> tuple[bool, str]:
        pass


class AmountLimitRule(FraudRule):

    def check(
        self,
        user_id: int,
        amount: Decimal,
        verification_level: str,
        daily_total: Decimal,
    ) -> tuple[bool, str]:
        amount = Decimal(str(amount))
        if amount < Decimal("5") or amount > Decimal("10000"):
            return False, "Amount must be between 5 and 10000 EGP"

        return True, "Amount is valid"


class DailyLimitRule(FraudRule):

    DAILY_LIMITS: ClassVar[dict[str, Decimal]] = {
        "basic": Decimal("5000"),
        "verified": Decimal("30000"),
    }

    def check(
        self,
        user_id: int,
        amount: Decimal,
        verification_level: str,
        daily_total: Decimal,
    ) -> tuple[bool, str]:
        if not verification_level or not isinstance(verification_level, str):
            return False, "Invalid verification level"

        limit = self.DAILY_LIMITS.get(verification_level.strip().lower())

        if limit is None:
            return False, "Invalid verification level"

        if Decimal(str(daily_total)) + Decimal(str(amount)) > limit:
            return False, "Daily limit exceeded"

        return True, "Daily limit is valid"
