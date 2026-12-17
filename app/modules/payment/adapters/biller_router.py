from decimal import Decimal

from .biller_wrapper import BillerClientWrapper, PaymentBillerResponse

# Same aliases Member 2's FeeServiceAdapter understands.
BILLER_ALIASES = {
    "AQUACO": "AQUACO",
    "WATER": "AQUACO",
    "ELECTROCO": "ELECTROCO",
    "ELECTRICITY": "ELECTROCO",
    "TOPUPNET": "TOPUPNET",
    "MOBILE": "TOPUPNET",
}


class BillerRouter:
    """Routes PayBillCommand calls to the right Member 3 adapter by biller_code."""

    def __init__(self, wrappers: dict[str, BillerClientWrapper]):
        self.wrappers = {key.upper(): value for key, value in wrappers.items()}

    def _resolve(self, biller_code: str) -> BillerClientWrapper:
        key = BILLER_ALIASES.get(str(biller_code).strip().upper())
        if key is None or key not in self.wrappers:
            raise ValueError(f"Unsupported biller_code: {biller_code}")
        return self.wrappers[key]

    def pay(
        self,
        biller_code: str,
        amount: Decimal,
        payment_ref: str,
        bill_reference: str | None = None,
        mobile_number: str | None = None,
    ) -> PaymentBillerResponse:
        return self._resolve(biller_code).pay(
            biller_code=biller_code,
            amount=amount,
            payment_ref=payment_ref,
            bill_reference=bill_reference,
            mobile_number=mobile_number,
        )

    def query_status(self, biller_code: str, payment_ref: str) -> PaymentBillerResponse:
        return self._resolve(biller_code).query_status(
            biller_code=biller_code,
            payment_ref=payment_ref,
        )
