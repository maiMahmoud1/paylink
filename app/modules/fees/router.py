from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.fees.models import (
    CommissionRequest,
    FeeRequest,
    FeeResponse,
    PromotionCreate,
    PromotionOut,
)
from app.modules.fees.service import fee_service

router = APIRouter(prefix="/fees", tags=["Fees & Commissions"])


@router.post("/calculate", response_model=FeeResponse)
def calculate_fee(data: FeeRequest, db: Session = Depends(get_db)):
    try:
        return fee_service.calculate_fee(
            db,
            data.service_type,
            data.bill_amount,
            data.biller_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/promotions", response_model=PromotionOut, status_code=201)
def create_promotion(data: PromotionCreate, db: Session = Depends(get_db)):
    try:
        return fee_service.create_promotion(
            db,
            data.biller_id,
            data.starts_at,
            data.ends_at,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/commission/calculate")
def calculate_commission(data: CommissionRequest, db: Session = Depends(get_db)):
    return fee_service.calculate_commission(
        db,
        data.fee_amount,
        data.payment_status,
        data.commission_rate,
    )
