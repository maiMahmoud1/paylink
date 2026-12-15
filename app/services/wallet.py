from decimal import Decimal
from datetime import datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models import Account, Wallet, LedgerEntry, WalletHold
from app.config import BASIC_DAILY_LIMIT, VERIFIED_DAILY_LIMIT, MIN_PAYMENT_AMOUNT, MAX_PAYMENT_AMOUNT

CENT = Decimal("0.01")

def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT)

def _locked_wallet(db: Session, account_id: int) -> Wallet:
    wallet = db.scalar(
        select(Wallet).where(Wallet.account_id == account_id).with_for_update()
    )
    if wallet is None:
        raise ValueError("Wallet not found")
    return wallet

def create_account(db: Session, full_name: str, email: str, account_type: str, verification_level: str):
    if db.scalar(select(Account).where(Account.email == email)):
        raise ValueError("Email already exists")
    account = Account(
        full_name=full_name, email=email, account_type=account_type,
        verification_level=verification_level
    )
    db.add(account)
    db.flush()
    wallet = Wallet(account_id=account.id)
    db.add(wallet)
    db.commit()
    db.refresh(account)
    return account

def top_up(db: Session, account_id: int, amount: Decimal, reference: str):
    amount = money(amount)
    if amount <= 0:
        raise ValueError("Amount must be positive")
    with db.begin():
        wallet = _locked_wallet(db, account_id)
        if db.scalar(select(LedgerEntry).where(
            LedgerEntry.reference == reference,
            LedgerEntry.entry_type == "top_up"
        )):
            raise ValueError("Duplicate top-up reference")
        wallet.available_balance += amount
        db.add(LedgerEntry(
            wallet_id=wallet.id, entry_type="top_up", amount=amount,
            available_delta=amount, held_delta=Decimal("0.00"),
            reference=reference, description="Wallet top-up"
        ))
    db.refresh(wallet)
    return wallet

def check_payment_limit(db: Session, account_id: int, amount: Decimal):
    account = db.get(Account, account_id)
    if account is None:
        raise ValueError("Account not found")
    if account.is_blocked:
        raise ValueError("Account is blocked")
    if amount < Decimal(MIN_PAYMENT_AMOUNT) or amount > Decimal(MAX_PAYMENT_AMOUNT):
        raise ValueError("Payment amount is outside the allowed single-payment range")
    limit = Decimal(VERIFIED_DAILY_LIMIT if account.verification_level == "verified" else BASIC_DAILY_LIMIT)
    today = datetime.utcnow().date()
    start = datetime.combine(today, datetime.min.time())
    spent = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(
        LedgerEntry.wallet_id == account.wallet.id,
        LedgerEntry.entry_type == "capture",
        LedgerEntry.created_at >= start
    ))
    if Decimal(spent or 0) + amount > limit:
        raise ValueError("Daily payment limit exceeded")

def place_hold(db: Session, account_id: int, amount: Decimal, payment_reference: str):
    amount = money(amount)
    if amount <= 0:
        raise ValueError("Amount must be positive")
    with db.begin():
        wallet = _locked_wallet(db, account_id)
        account = db.get(Account, account_id)
        if account is None or account.is_blocked:
            raise ValueError("Account is missing or blocked")
        existing = db.scalar(select(WalletHold).where(
            WalletHold.payment_reference == payment_reference
        ))
        if existing:
            raise ValueError("Payment reference already has a hold")
        if wallet.available_balance < amount:
            raise ValueError("Insufficient available balance")
        wallet.available_balance -= amount
        wallet.held_balance += amount
        db.add(WalletHold(
            wallet_id=wallet.id, payment_reference=payment_reference,
            amount=amount, status="active"
        ))
        db.add(LedgerEntry(
            wallet_id=wallet.id, entry_type="hold", amount=amount,
            available_delta=-amount, held_delta=amount,
            reference=payment_reference, description="Funds held for payment"
        ))
    db.refresh(wallet)
    return wallet

def capture_hold(db: Session, payment_reference: str):
    with db.begin():
        hold = db.scalar(select(WalletHold).where(
            WalletHold.payment_reference == payment_reference
        ).with_for_update())
        if hold is None:
            raise ValueError("Hold not found")
        if hold.status != "active":
            raise ValueError("Hold is not active")
        wallet = db.scalar(select(Wallet).where(Wallet.id == hold.wallet_id).with_for_update())
        wallet.held_balance -= hold.amount
        hold.status = "captured"
        db.add(LedgerEntry(
            wallet_id=wallet.id, entry_type="capture", amount=hold.amount,
            available_delta=Decimal("0.00"), held_delta=-hold.amount,
            reference=payment_reference, description="Held funds captured"
        ))
    db.refresh(wallet)
    return wallet

def release_hold(db: Session, payment_reference: str, refund: bool = False):
    with db.begin():
        hold = db.scalar(select(WalletHold).where(
            WalletHold.payment_reference == payment_reference
        ).with_for_update())
        if hold is None:
            raise ValueError("Hold not found")
        if hold.status != "active":
            raise ValueError("Hold is not active")
        wallet = db.scalar(select(Wallet).where(Wallet.id == hold.wallet_id).with_for_update())
        wallet.held_balance -= hold.amount
        wallet.available_balance += hold.amount
        hold.status = "refunded" if refund else "released"
        db.add(LedgerEntry(
            wallet_id=wallet.id, entry_type="refund" if refund else "release",
            amount=hold.amount, available_delta=hold.amount,
            held_delta=-hold.amount, reference=payment_reference,
            description="Funds returned to available balance"
        ))
    db.refresh(wallet)
    return wallet
