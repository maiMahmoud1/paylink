from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import (
    BASIC_DAILY_LIMIT,
    MAX_PAYMENT_AMOUNT,
    MIN_PAYMENT_AMOUNT,
    VERIFIED_DAILY_LIMIT,
)
from app.models import LedgerEntry, Payment, User, Wallet

CENT = Decimal("0.01")


@contextmanager
def _transaction(db: Session):
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def money(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT)


def _locked_wallet(db: Session, user_id: int) -> Wallet:
    wallet = db.scalar(
        select(Wallet).where(Wallet.user_id == user_id).with_for_update()
    )
    if wallet is None:
        raise ValueError("Wallet not found")
    return wallet


def get_wallet_balances(db: Session, wallet_id: int) -> tuple[Decimal, Decimal]:
    available = db.scalar(
        select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
            LedgerEntry.wallet_id == wallet_id,
            LedgerEntry.bucket == "AVAILABLE",
        )
    )
    held = db.scalar(
        select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
            LedgerEntry.wallet_id == wallet_id,
            LedgerEntry.bucket == "HELD",
        )
    )
    return money(available or 0), money(held or 0)


def create_user(
    db: Session,
    full_name: str,
    email: str,
    phone: str,
    password_hash: str,
    role: str = "customer",
    verification_level: str = "basic",
) -> User:
    if db.scalar(select(User).where(User.email == email)):
        raise ValueError("Email already exists")
    if db.scalar(select(User).where(User.phone == phone)):
        raise ValueError("Phone already exists")

    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        password_hash=password_hash,
        role=role,
        verification_level=verification_level,
    )
    db.add(user)
    db.flush()

    if role == "customer":
        db.add(Wallet(user_id=user.id, currency="EGP"))

    db.commit()
    db.refresh(user)
    return user


def top_up(db: Session, user_id: int, amount: Decimal, reference: str) -> Wallet:
    amount = money(amount)
    if amount <= 0:
        raise ValueError("Amount must be positive")

    with _transaction(db):
        wallet = _locked_wallet(db, user_id)
        if db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.reference_key == reference,
                LedgerEntry.entry_type == "TOPUP",
            )
        ):
            raise ValueError("Duplicate top-up reference")

        db.add(
            LedgerEntry(
                wallet_id=wallet.id,
                payment_id=None,
                entry_type="TOPUP",
                bucket="AVAILABLE",
                amount=amount,
                reference_key=reference,
                description="Wallet top-up",
            )
        )

    db.refresh(wallet)
    return wallet


def check_payment_limit(db: Session, user_id: int, amount: Decimal) -> None:
    amount = money(amount)
    user = db.get(User, user_id)
    if user is None:
        raise ValueError("User not found")
    if user.is_blocked:
        raise ValueError("User is blocked")
    if amount < money(MIN_PAYMENT_AMOUNT) or amount > money(MAX_PAYMENT_AMOUNT):
        raise ValueError("Payment amount is outside the allowed single-payment range")

    wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id))
    if wallet is None:
        raise ValueError("Wallet not found")

    limit = money(
        VERIFIED_DAILY_LIMIT
        if user.verification_level == "verified"
        else BASIC_DAILY_LIMIT
    )
    today_start = datetime.now(UTC).replace(
        hour=0, minute=0, second=0, microsecond=0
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
    if money(used_today or 0) + amount > limit:
        raise ValueError("Daily payment limit exceeded")


def hold_funds(
    db: Session, user_id: int, amount: Decimal, payment_ref: str
) -> int:
    amount = money(amount)
    if amount <= 0:
        raise ValueError("Amount must be positive")

    with _transaction(db):
        wallet = _locked_wallet(db, user_id)
        user = db.get(User, user_id)
        if user is None or user.is_blocked:
            raise ValueError("User is missing or blocked")

        existing = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.reference_key == f"HOLD:{payment_ref}",
                LedgerEntry.entry_type == "HOLD",
                LedgerEntry.bucket == "HELD",
            )
        )
        if existing:
            raise ValueError("Payment reference already has a hold")

        check_payment_limit(db, user_id, amount)

        available, _ = get_wallet_balances(db, wallet.id)
        if available < amount:
            raise ValueError("Insufficient available balance")

        payment = db.scalar(
            select(Payment).where(Payment.payment_ref == payment_ref)
        )
        payment_id = payment.id if payment else None

        db.add(
            LedgerEntry(
                wallet_id=wallet.id,
                payment_id=payment_id,
                entry_type="HOLD",
                bucket="AVAILABLE",
                amount=-amount,
                reference_key=f"HOLD:{payment_ref}",
                description=f"Funds held for {payment_ref}",
            )
        )
        held_entry = LedgerEntry(
            wallet_id=wallet.id,
            payment_id=payment_id,
            entry_type="HOLD",
            bucket="HELD",
            amount=amount,
            reference_key=f"HOLD:{payment_ref}",
            description=f"Held bucket credit for {payment_ref}",
        )
        db.add(held_entry)
        db.flush()
        hold_id = held_entry.id

    return hold_id


def capture_hold(db: Session, hold_id: int) -> None:
    with _transaction(db):
        hold = db.scalar(
            select(LedgerEntry)
            .where(
                LedgerEntry.id == hold_id,
                LedgerEntry.entry_type == "HOLD",
                LedgerEntry.bucket == "HELD",
            )
            .with_for_update()
        )
        if hold is None:
            raise ValueError("Hold not found")

        already_settled = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.reference_key.in_(
                    [f"CAPTURE:{hold_id}", f"RELEASE:{hold_id}", f"REFUND:{hold_id}"]
                )
            )
        )
        if already_settled:
            raise ValueError("Hold is not active")

        amount = money(hold.amount)
        db.add(
            LedgerEntry(
                wallet_id=hold.wallet_id,
                payment_id=hold.payment_id,
                entry_type="CAPTURE",
                bucket="HELD",
                amount=-amount,
                reference_key=f"CAPTURE:{hold_id}",
                description=f"Held funds captured for hold {hold_id}",
            )
        )


def release_hold(db: Session, hold_id: int, refund: bool = False) -> None:
    with _transaction(db):
        hold = db.scalar(
            select(LedgerEntry)
            .where(
                LedgerEntry.id == hold_id,
                LedgerEntry.entry_type == "HOLD",
                LedgerEntry.bucket == "HELD",
            )
            .with_for_update()
        )
        if hold is None:
            raise ValueError("Hold not found")

        already_settled = db.scalar(
            select(LedgerEntry).where(
                LedgerEntry.reference_key.in_(
                    [f"CAPTURE:{hold_id}", f"RELEASE:{hold_id}", f"REFUND:{hold_id}"]
                )
            )
        )
        if already_settled:
            raise ValueError("Hold is not active")

        amount = money(hold.amount)
        entry_type = "REFUND" if refund else "RELEASE"
        ref_key = f"{entry_type}:{hold_id}"

        db.add(
            LedgerEntry(
                wallet_id=hold.wallet_id,
                payment_id=hold.payment_id,
                entry_type=entry_type,
                bucket="HELD",
                amount=-amount,
                reference_key=ref_key,
                description=f"Funds released from HELD for hold {hold_id}",
            )
        )
        db.add(
            LedgerEntry(
                wallet_id=hold.wallet_id,
                payment_id=hold.payment_id,
                entry_type=entry_type,
                bucket="AVAILABLE",
                amount=amount,
                reference_key=ref_key,
                description=f"Funds returned to AVAILABLE for hold {hold_id}",
            )
        )
