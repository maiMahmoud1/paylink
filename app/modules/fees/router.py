
from fastapi import APIRouter, HTTPException

from app.modules.fees.models import CommissionRequest, FeeRequest, PromotionCreate
from app.modules.fees.service import fee_service

router = APIRouter(prefix="/fees", tags=["Fees & Commissions"])


@router.post("/calculate")
def calculate_fee(data: FeeRequest):
    try:
        return fee_service.calculate_fee(
            data.service_type,
            data.bill_amount,
            data.biller_id
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/promotions", status_code=201)
def create_promotion(data: PromotionCreate):
    try:
        return fee_service.create_promotion(
            data.biller_id,
            data.starts_at,
            data.ends_at
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
@router.post("/commission/calculate")
def calculate_commission(data: CommissionRequest):
    return fee_service.calculate_commission(
        data.fee_amount,
        data.payment_status,
        data.commission_rate
    )