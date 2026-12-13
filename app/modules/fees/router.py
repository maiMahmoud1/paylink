from fastapi import APIRouter, HTTPException

from app.modules.fees.models import FeeRequest
from app.modules.fees.service import fee_service

router = APIRouter(prefix="/fees", tags=["Fees & Commissions"])


@router.post("/calculate")
def calculate_fee(data: FeeRequest):
    try:
        return fee_service.calculate_fee(
            data.service_type,
            data.bill_amount
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))