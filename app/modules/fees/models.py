
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class FeeRequest(BaseModel):
    service_type: str
    bill_amount: Decimal = Field(gt=0)
    biller_id: int | None = Field(default=None, gt=0)


class FeeResponse(BaseModel):
    bill_amount: Decimal
    fee_amount: Decimal
    total_amount: Decimal


class PromotionCreate(BaseModel):
    biller_id: int = Field(gt=0)
    starts_at: datetime
    ends_at: datetime

    @field_validator("starts_at", "ends_at")
    @classmethod
    def validate_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Date must include a timezone")
        return value

    @field_validator("ends_at")
    @classmethod
    def validate_dates(cls, value, info):
        starts_at = info.data.get("starts_at")
        if starts_at is not None and value <= starts_at:
            raise ValueError("Promotion end date must be after start date")
        return value


class CommissionRequest(BaseModel):
    fee_amount: Decimal = Field(ge=0)
    payment_status: str
    commission_rate: Decimal = Field(default=Decimal("0.40"), ge=0, le=1)
