from fastapi import APIRouter, HTTPException

from app.modules.fraud.models import FraudCheckRequest
from app.modules.fraud.service import fraud_service

router = APIRouter(prefix="/fraud", tags=["Fraud Detection"])


@router.post("/check")
def check_payment(data: FraudCheckRequest):
    try:
        allowed, message = fraud_service.check_payment(
            user_id=data.user_id,
            amount=data.amount,
            verification_level=data.verification_level,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return {"allowed": allowed, "message": message}


@router.post("/block/{user_id}")
def block_user(user_id: int, reason: str = "Manual block"):
    return fraud_service.block_user(user_id)


@router.post("/unblock/{user_id}")
def unblock_user(user_id: int):
    return fraud_service.unblock_user(user_id)


@router.get("/status/{user_id}")
def get_block_status(user_id: int):
    return {
        "user_id": user_id,
        "is_blocked": fraud_service.get_block_status(user_id),
    }
