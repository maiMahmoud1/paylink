from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class PaymentContext:
    payment_ref: str
    user_id: int
    biller_code: str
    amount: Decimal
    bill_reference: str | None = None
    mobile_number: str | None = None
    fee_amount: Decimal = Decimal("0.00")
    commission_amount: Decimal = Decimal("0.00")
    hold_id: int | str | None = None
    hold_released: bool = False
    status: str = "Initiated"
    failure_reason: str | None = None


class PaymentCommand(ABC):
    @abstractmethod
    def execute(self) -> PaymentContext:
        pass

    @abstractmethod
    def compensate(self) -> PaymentContext:
        pass
