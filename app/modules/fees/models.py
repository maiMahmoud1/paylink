from decimal import Decimal

from pydantic import BaseModel, Field


class FeeRequest(BaseModel):
    service_type: str
    bill_amount: Decimal = Field(gt=0)


class FeeResponse(BaseModel):
    bill_amount: Decimal
    fee_amount: Decimal
    total_amount: Decimal