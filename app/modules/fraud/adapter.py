from datetime import datetime, timezone
from decimal import Decimal
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LedgerEntry, User, Wallet
from app.modules.fraud.service import FraudService, fraud_service


class UserVerificationProvider(Protocol):
    def get_verification_level(self, db: Session, user_id: int) -> str:
        ...


class DailyTotalProvider(Protocol):
    def get_daily_total(self, db: Session, user_id: int) -> Decimal:
        ...


class Member1VerificationProvider:
    def get_verification_level(self, db: Session, user_id: int) -> str:
        user = db.get(User, user_id)
        if user is None:
            raise ValueError("User not found")
        return user.verification_level


class Member1DailyTotalProvider:
    def get_daily_total(self, db: Session, user_id: int) -> Decimal:
        wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id))
        if wallet is None:
            raise ValueError("Wallet not found")

        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0, tzinfo=None
        )

        used_today = db.scalar(
            select(func.coalesce(func.sum(func.abs(LedgerEntry.amount)), 0)).where(
                LedgerEntry.wallet_id == wallet.id,
                LedgerEntry.bucket == "AVAILABLE",
                LedgerEntry.entry_type.in_(["HOLD", "CAPTURE"]),
                LedgerEntry.amount < 0,
                LedgerEntry.created_at >= today_start,
            )
        )
        return Decimal(str(used_today or 0)).quantize(Decimal("0.01"))


class FraudServiceAdapter:
    def __init__(
        self,
        service: FraudService,
        verification_provider: UserVerificationProvider,
        daily_total_provider: DailyTotalProvider,
    ) -> None:
        self.service = service
        self.verification_provider = verification_provider
        self.daily_total_provider = daily_total_provider

    def validate(
        self,
        db: Session,
        user_id: int,
        biller_code: str,
        amount: Decimal,
    ) -> tuple[bool, str]:
        verification_level = self.verification_provider.get_verification_level(
            db, user_id
        )
        daily_total = self.daily_total_provider.get_daily_total(db, user_id)

        return self.service.check_payment(
            db=db,
            user_id=user_id,
            amount=amount,
            biller_code=biller_code,
            verification_level=verification_level,
            daily_total=daily_total,
        )


fraud_adapter = FraudServiceAdapter(
    service=fraud_service,
    verification_provider=Member1VerificationProvider(),
    daily_total_provider=Member1DailyTotalProvider(),
)
