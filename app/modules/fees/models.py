from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FeeRule(Base):
    __tablename__ = "fee_rules"
    __table_args__ = (
        CheckConstraint("fixed_fee >= 0", name="ck_fee_rule_fixed_nonnegative"),
        CheckConstraint(
            "percentage_rate >= 0 AND percentage_rate <= 1",
            name="ck_fee_rule_percentage_valid",
        ),
        CheckConstraint(
            "commission_rate >= 0 AND commission_rate <= 1",
            name="ck_fee_rule_commission_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    service_type: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )
    fixed_fee: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    percentage_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), default=Decimal("0.0000"), nullable=False
    )
    commission_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), default=Decimal("0.4000"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class Promotion(Base):
    __tablename__ = "promotions"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ck_promotion_dates_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    biller_id: Mapped[int] = mapped_column(
        ForeignKey("billers.id"), nullable=False
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class FeeRequest(BaseModel):
    service_type: str
    bill_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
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


class PromotionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    biller_id: int
    starts_at: datetime
    ends_at: datetime
    is_active: bool


class CommissionRequest(BaseModel):
    fee_amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    payment_status: str
    commission_rate: Decimal = Field(default=Decimal("0.40"), ge=0, le=1)
