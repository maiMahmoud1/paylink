from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import ClassVar


class FraudRule(ABC):
    def __init__(self) -> None:
        self._next_rule: FraudRule | None = None

    def set_next(self, rule: FraudRule) -> FraudRule:
        self._next_rule = rule
        return rule

    def handle(
        self,
        user_id: int,
        amount: Decimal,
        verification_level: str,
        daily_total: Decimal,
    ) -> tuple[bool, str]:
        allowed, message = self.check(
            user_id, amount, verification_level, daily_total
        )
        if not allowed:
            return False, message

        if self._next_rule is not None:
            return self._next_rule.handle(
                user_id, amount, verification_level, daily_total
            )

        return True, "All fraud checks passed"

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


def build_fraud_chain() -> FraudRule:
    amount_rule = AmountLimitRule()
    daily_rule = DailyLimitRule()
    amount_rule.set_next(daily_rule)
    return amount_rule
