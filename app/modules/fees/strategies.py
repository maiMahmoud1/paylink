from abc import ABC, abstractmethod
from decimal import Decimal, ROUND_HALF_UP


class FeeStrategy(ABC):

    @abstractmethod
    def calculate(self, amount: Decimal) -> Decimal:
        pass


class FixedFeeStrategy(FeeStrategy):

    def calculate(self, amount: Decimal) -> Decimal:
        return Decimal("2.50")


class MobileFeeStrategy(FeeStrategy):

    def calculate(self, amount: Decimal) -> Decimal:
        fee = amount * Decimal("0.015")
        fee = max(fee, Decimal("1.00"))

        return fee.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )


class InternetFeeStrategy(FeeStrategy):

    def calculate(self, amount: Decimal) -> Decimal:
        if amount <= Decimal("200"):
            return Decimal("2.00")

        return Decimal("4.00")