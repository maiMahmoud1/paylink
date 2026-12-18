from decimal import Decimal

from app.database import SessionLocal

BILLER_TO_SERVICE_TYPE = {
    "AQUACO": "water",
    "WATER": "water",
    "ELECTROCO": "electricity",
    "ELECTRICITY": "electricity",
    "TOPUPNET": "mobile",
    "MOBILE": "mobile",
    "INTERNET": "internet",
}


class FeeServiceAdapter:
    def __init__(
        self,
        fee_service,
        biller_id: int | None = None,
        session_factory=SessionLocal,
    ):
        self.fee_service = fee_service
        self.biller_id = biller_id
        self.session_factory = session_factory

    def _resolve_service_type(self, biller_code: str) -> str:
        key = biller_code.strip().upper()
        if key not in BILLER_TO_SERVICE_TYPE:
            raise ValueError(
                f"Unsupported biller_code for fee calculation: {biller_code}"
            )
        return BILLER_TO_SERVICE_TYPE[key]

    def calculate_fee(self, biller_code: str, amount: Decimal) -> Decimal:
        service_type = self._resolve_service_type(biller_code)

        with self.session_factory() as db:
            result = self.fee_service.calculate_fee(
                db=db,
                service_type=service_type,
                amount=amount,
                biller_id=self.biller_id,
            )

        return Decimal(str(result["fee_amount"]))

    def calculate_commission(
        self,
        biller_code: str,
        amount: Decimal,
        status: str = "completed",
    ) -> Decimal:
        fee_amount = self.calculate_fee(biller_code, amount)

        with self.session_factory() as db:
            result = self.fee_service.calculate_commission(
                db=db,
                fee_amount=fee_amount,
                payment_status=status,
            )

        return Decimal(str(result["commission_amount"]))


class FraudServiceAdapter:
    def __init__(
        self,
        fraud_service,
        verification_level: str = "basic",
        daily_total_provider=None,
    ):
        self.fraud_service = fraud_service
        self.verification_level = verification_level
        self.daily_total_provider = daily_total_provider

    def validate(self, user_id: int, biller_code: str, amount: Decimal) -> None:
        daily_total = (
            self.daily_total_provider(user_id)
            if callable(self.daily_total_provider)
            else Decimal("0.00")
        )

        allowed, reason = self.fraud_service.check_payment(
            user_id=user_id,
            amount=amount,
            verification_level=self.verification_level,
            daily_total=Decimal(str(daily_total)),
        )

        if not allowed:
            raise ValueError(reason)
