from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.modules.payment.service import PaymentConflictError, get_payment_service

router = APIRouter(prefix="/payments", tags=["Payment Processing"])


class PayBillRequest(BaseModel):
    user_id: int = Field(gt=0)
    biller_code: str = Field(min_length=2, max_length=30)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    payment_ref: str | None = Field(default=None, min_length=1, max_length=100)
    bill_reference: str | None = None
    mobile_number: str | None = None


@router.post("", status_code=201)
def pay_bill(payload: PayBillRequest):
    service = get_payment_service()
    if service is None:
        raise HTTPException(status_code=503, detail="Payment service is unavailable")

    try:
        ctx = service.pay_bill(
            payment_ref=payload.payment_ref or f"PAY-{uuid4().hex[:16].upper()}",
            user_id=payload.user_id,
            biller_code=payload.biller_code,
            amount=payload.amount,
            bill_reference=payload.bill_reference,
            mobile_number=payload.mobile_number,
        )
    except PaymentConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "payment_ref": ctx.payment_ref,
        "user_id": ctx.user_id,
        "biller_code": ctx.biller_code,
        "amount": str(ctx.amount),
        "fee_amount": str(ctx.fee_amount),
        "commission_amount": str(ctx.commission_amount),
        "status": ctx.status,
        "failure_reason": ctx.failure_reason,
    }
