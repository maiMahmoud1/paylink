from decimal import Decimal

from app.modules.fees.strategies import (
    FixedFeeStrategy,
    InternetFeeStrategy,
    MobileFeeStrategy,
)


class FeeService:

    def __init__(self):
        self.strategies = {
            "electricity": FixedFeeStrategy(),
            "water": FixedFeeStrategy(),
            "mobile": MobileFeeStrategy(),
            "internet": InternetFeeStrategy()
        }

    def calculate_fee(self, service_type: str, amount: Decimal):
        strategy = self.strategies.get(service_type.lower())

        if strategy is None:
            raise ValueError("Unsupported service type")

        fee = strategy.calculate(amount)

        return {
            "bill_amount": amount,
            "fee_amount": fee,
            "total_amount": amount + fee
        }


fee_service = FeeService()