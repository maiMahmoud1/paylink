from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import AccountCreate, AccountOut, WalletOut, MoneyRequest, ReconciliationOut
from app.models import Wallet, LedgerEntry, ReconciliationMismatch
from app.services.wallet import create_account, top_up, place_hold, capture_hold, release_hold
from app.services.reconciliation import reconcile_csv

router = APIRouter(tags=["Accounts, Wallet & Reconciliation"])

@router.post("/accounts", response_model=AccountOut, status_code=201)
def register_account(payload: AccountCreate, db: Session = Depends(get_db)):
    try:
        return create_account(db, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

@router.get("/wallets/{account_id}", response_model=WalletOut)
def get_wallet(account_id: int, db: Session = Depends(get_db)):
    wallet = db.query(Wallet).filter(Wallet.account_id == account_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return wallet

@router.post("/wallets/{account_id}/top-ups", response_model=WalletOut)
def wallet_top_up(account_id: int, payload: MoneyRequest, db: Session = Depends(get_db)):
    try:
        return top_up(db, account_id, payload.amount, payload.reference)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/wallets/{account_id}/holds", response_model=WalletOut)
def wallet_hold(account_id: int, payload: MoneyRequest, db: Session = Depends(get_db)):
    try:
        return place_hold(db, account_id, payload.amount, payload.reference)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/payments/{payment_reference}/capture", response_model=WalletOut)
def capture_payment_hold(payment_reference: str, db: Session = Depends(get_db)):
    try:
        return capture_hold(db, payment_reference)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/payments/{payment_reference}/release", response_model=WalletOut)
def release_payment_hold(payment_reference: str, db: Session = Depends(get_db)):
    try:
        return release_hold(db, payment_reference)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/payments/{payment_reference}/refund", response_model=WalletOut)
def refund_payment_hold(payment_reference: str, db: Session = Depends(get_db)):
    try:
        return release_hold(db, payment_reference, refund=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.get("/wallets/{account_id}/ledger")
def wallet_ledger(account_id: int, db: Session = Depends(get_db)):
    wallet = db.query(Wallet).filter(Wallet.account_id == account_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    entries = db.query(LedgerEntry).filter(LedgerEntry.wallet_id == wallet.id).order_by(LedgerEntry.id).all()
    return entries

@router.post("/reconciliation/run", response_model=ReconciliationOut)
async def run_reconciliation(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV settlement files are supported")
    temp_path = Path("settlement_upload.csv")
    try:
        content = await file.read()
        temp_path.write_bytes(content)
        result = reconcile_csv(db, str(temp_path))
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        if temp_path.exists():
            temp_path.unlink()

@router.get("/reconciliation/mismatches")
def list_mismatches(db: Session = Depends(get_db)):
    return db.query(ReconciliationMismatch).order_by(ReconciliationMismatch.created_at.desc()).all()
