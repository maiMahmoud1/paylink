from fastapi import APIRouter
from app.modules.fraud.models import (
    FraudCheckRequest,
    FraudCheckResponse
)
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