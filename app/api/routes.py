from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import LedgerEntry, ReconciliationItem, Wallet
from app.schemas import MoneyRequest, ReconciliationOut, UserCreate, UserOut, WalletOut
from app.services.reconciliation import reconcile_csv
from app.services.wallet import (
    capture_hold,
    create_user,
    get_wallet_balances,
    hold_funds,
    release_hold,
    top_up,
)

router = APIRouter(tags=["Users, Wallet & Reconciliation"])


@router.post("/users", response_model=UserOut, status_code=201)
def register_user(payload: UserCreate, db: Session = Depends(get_db)):
    try:
        return create_user(db, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/wallets/{user_id}", response_model=WalletOut)
def get_wallet(user_id: int, db: Session = Depends(get_db)):
    wallet = db.query(Wallet).filter(Wallet.user_id == user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    available, held = get_wallet_balances(db, wallet.id)
    return {
        "id": wallet.id,
        "user_id": wallet.user_id,
        "currency": wallet.currency,
        "available_balance": available,
        "held_balance": held,
    }


@router.post("/wallets/{user_id}/top-ups", response_model=WalletOut)
def wallet_top_up(user_id: int, payload: MoneyRequest, db: Session = Depends(get_db)):
    try:
        wallet = top_up(db, user_id, payload.amount, payload.reference)
        available, held = get_wallet_balances(db, wallet.id)
        return {
            "id": wallet.id,
            "user_id": wallet.user_id,
            "currency": wallet.currency,
            "available_balance": available,
            "held_balance": held,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/wallets/{user_id}/holds")
def wallet_hold(user_id: int, payload: MoneyRequest, db: Session = Depends(get_db)):
    try:
        hold_id = hold_funds(db, user_id, payload.amount, payload.reference)
        return {"hold_id": hold_id, "user_id": user_id, "payment_ref": payload.reference}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/holds/{hold_id}/capture")
def capture_payment_hold(hold_id: int, db: Session = Depends(get_db)):
    try:
        capture_hold(db, hold_id)
        return {"hold_id": hold_id, "status": "captured"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/holds/{hold_id}/release")
def release_payment_hold(hold_id: int, db: Session = Depends(get_db)):
    try:
        release_hold(db, hold_id)
        return {"hold_id": hold_id, "status": "released"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/holds/{hold_id}/refund")
def refund_payment_hold(hold_id: int, db: Session = Depends(get_db)):
    try:
        release_hold(db, hold_id, refund=True)
        return {"hold_id": hold_id, "status": "refunded"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/wallets/{user_id}/ledger")
def wallet_ledger(user_id: int, db: Session = Depends(get_db)):
    wallet = db.query(Wallet).filter(Wallet.user_id == user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return (
        db.query(LedgerEntry)
        .filter(LedgerEntry.wallet_id == wallet.id)
        .order_by(LedgerEntry.id)
        .all()
    )


@router.post("/reconciliation/run", response_model=ReconciliationOut)
async def run_reconciliation(
    biller_id: int,
    batch_ref: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV settlement files are supported")
    temp_path = Path("settlement_upload.csv")
    try:
        content = await file.read()
        temp_path.write_bytes(content)
        return reconcile_csv(db, str(temp_path), biller_id=biller_id, batch_ref=batch_ref)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if temp_path.exists():
            temp_path.unlink()


@router.get("/reconciliation/items")
def list_reconciliation_items(db: Session = Depends(get_db)):
    return (
        db.query(ReconciliationItem)
        .order_by(ReconciliationItem.created_at.desc())
        .all()
    )
