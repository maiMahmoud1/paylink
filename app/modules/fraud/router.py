
from fastapi import APIRouter

from app.modules.fraud.models import FraudCheckRequest, FraudCheckResponse
from app.modules.fraud.service import fraud_service

router = APIRouter(prefix="/fraud", tags=["Fraud Detection"])


@router.post("/check", response_model=FraudCheckResponse)
def check_payment(data: FraudCheckRequest):
    allowed, message = fraud_service.check_payment(
        data.user_id,
        data.amount,
        data.verification_level,
        daily_total=0
    )

    return {
        "allowed": allowed,
        "message": message
    }


@router.post("/block/{user_id}")
def block_user(user_id: int):
    return fraud_service.block_user(user_id)


@router.post("/unblock/{user_id}")
def unblock_user(user_id: int):
    return fraud_service.unblock_user(user_id)

@router.get("/status/{user_id}")
def get_block_status(user_id: int):
    return {
        "user_id": user_id,
        "is_blocked": fraud_service.get_block_status(user_id)
    }