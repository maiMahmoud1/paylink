from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.fraud.models import (
    AccountBlockOut,
    FraudCheckRequest,
    FraudCheckResponse,
)
from app.modules.fraud.service import fraud_service

router = APIRouter(prefix="/fraud", tags=["Fraud Detection"])


@router.post("/check", response_model=FraudCheckResponse)
def check_payment(data: FraudCheckRequest, db: Session = Depends(get_db)):
    try:
        allowed, message = fraud_service.check_payment(
            db=db,
            user_id=data.user_id,
            amount=data.amount,
            biller_code=data.biller_code,
            verification_level=data.verification_level,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return {
        "allowed": allowed,
        "message": message,
    }


@router.post("/block/{user_id}", response_model=AccountBlockOut)
def block_user(
    user_id: int,
    reason: str = "Manual block",
    db: Session = Depends(get_db),
):
    return fraud_service.block_user(db, user_id, reason=reason)


@router.post("/unblock/{user_id}", response_model=AccountBlockOut)
def unblock_user(user_id: int, db: Session = Depends(get_db)):
    try:
        return fraud_service.unblock_user(db, user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/status/{user_id}")
def get_block_status(user_id: int, db: Session = Depends(get_db)):
    return {
        "user_id": user_id,
        "is_blocked": fraud_service.get_block_status(db, user_id),
    }
