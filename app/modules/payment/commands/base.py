from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional


@dataclass
class PaymentContext:
    payment_ref: str
    user_id: int
    biller_code: str
    amount: Decimal
    fee_amount: Decimal = Decimal("0.00")
    commission_amount: Decimal = Decimal("0.00")
    hold_id: Optional[str] = None
    hold_released: bool = False
    status: str = "Initiated"
    failure_reason: Optional[str] = None


class PaymentCommand(ABC):
    @abstractmethod
    def execute(self) -> PaymentContext:
        pass

    @abstractmethod
    def compensate(self) -> PaymentContext:
        pass
