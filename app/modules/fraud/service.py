from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.events import DomainEvent, event_bus
from app.modules.fraud.models import AccountBlock, FraudAttempt
from app.modules.fraud.rules import AmountLimitRule, DailyLimitRule


class FraudService:
    def __init__(self):
        self.rules = [
            AmountLimitRule(),
            DailyLimitRule(),
        ]

    def _publish_event(self, event_type: str, user_id: int, reason: str):
        event_bus.publish(
            DomainEvent(
                event_type=event_type,
                producer="fraud",
                correlation_id=str(user_id),
                payload={
                    "user_id": user_id,
                    "reason": reason,
                },
            )
        )

    def _record_attempt(
        self,
        db: Session,
        user_id: int,
        amount: Decimal,
        verification_level: str,
        allowed: bool,
        reason: str,
        biller_code: str | None = None,
    ) -> FraudAttempt:
        attempt = FraudAttempt(
            user_id=user_id,
            biller_code=biller_code,
            amount=amount,
            verification_level=verification_level,
            allowed=allowed,
            reason=reason,
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        return attempt

    def _get_active_block(self, db: Session, user_id: int) -> AccountBlock | None:
        return db.scalar(
            select(AccountBlock).where(
                AccountBlock.user_id == user_id,
                AccountBlock.is_active.is_(True),
            )
        )

    def block_user(
        self, db: Session, user_id: int, reason: str = "Manual account block"
    ) -> AccountBlock:
        block = db.scalar(select(AccountBlock).where(AccountBlock.user_id == user_id))
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if block is None:
            block = AccountBlock(
                user_id=user_id,
                reason=reason,
                is_active=True,
                blocked_at=now,
                unblocked_at=None,
            )
            db.add(block)
        else:
            block.reason = reason
            block.is_active = True
            block.blocked_at = now
            block.unblocked_at = None

        db.commit()
        db.refresh(block)

        self._publish_event("AccountBlocked", user_id, reason)
        return block

    def unblock_user(self, db: Session, user_id: int) -> AccountBlock:
        block = self._get_active_block(db, user_id)
        if block is None:
            raise ValueError("Account is not blocked")

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        block.is_active = False
        block.unblocked_at = now
        db.commit()
        db.refresh(block)

        self._publish_event("AccountUnblocked", user_id, "Manual account unblock")
        return block

    def get_block_status(self, db: Session, user_id: int) -> bool:
        block = self._get_active_block(db, user_id)
        if block is None:
            return False

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if (
            block.reason.startswith("Too many attempts")
            and now >= block.blocked_at + timedelta(minutes=10)
        ):
            block.is_active = False
            block.unblocked_at = now
            db.commit()
            return False

        return True

    def _reject_payment(
        self,
        db: Session,
        user_id: int,
        amount: Decimal,
        verification_level: str,
        reason: str,
        biller_code: str | None = None,
    ) -> tuple[bool, str]:
        self._record_attempt(
            db, user_id, amount, verification_level, False, reason, biller_code
        )
        self._publish_event("FraudCheckRejected", user_id, reason)
        return False, reason

    def check_payment(
        self,
        db: Session,
        user_id: int,
        amount: Decimal,
        biller_code: str | None = None,
        verification_level: str | None = None,
        daily_total: Decimal | None = None,
    ) -> tuple[bool, str]:
        if verification_level is None:
            raise ValueError("verification_level must be provided from Member 1")

        if daily_total is None:
            raise ValueError("daily_total must be provided from Wallet/Ledger")

        amount = Decimal(str(amount))
        daily_total = Decimal(str(daily_total))

        if self.get_block_status(db, user_id):
            return self._reject_payment(
                db,
                user_id,
                amount,
                verification_level,
                "Account is blocked",
                biller_code,
            )

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        window_start = now - timedelta(seconds=60)

        recent_attempts = db.scalar(
            select(func.count(FraudAttempt.id)).where(
                FraudAttempt.user_id == user_id,
                FraudAttempt.created_at >= window_start,
            )
        ) or 0

        if recent_attempts >= 5:
            reason = "Too many attempts. Account blocked for 10 minutes"
            self.block_user(db, user_id, reason=reason)
            return self._reject_payment(
                db,
                user_id,
                amount,
                verification_level,
                reason,
                biller_code,
            )

        for rule in self.rules:
            allowed, message = rule.check(
                user_id, amount, verification_level, daily_total
            )
            if not allowed:
                return self._reject_payment(
                    db,
                    user_id,
                    amount,
                    verification_level,
                    message,
                    biller_code,
                )

        reason = "Payment passed fraud checks"
        self._record_attempt(
            db, user_id, amount, verification_level, True, reason, biller_code
        )
        return True, reason


fraud_service = FraudService()
