from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FraudAttempt(Base):
    __tablename__ = "fraud_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    biller_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    verification_level: Mapped[str] = mapped_column(String(50), nullable=False)
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class AccountBlock(Base):
    __tablename__ = "account_blocks"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, nullable=False, unique=True, index=True
    )
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    blocked_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    unblocked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FraudCheckRequest(BaseModel):
    user_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    biller_code: str | None = None
    verification_level: str | None = None


class FraudCheckResponse(BaseModel):
    allowed: bool
    message: str


class FraudAttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    biller_code: str | None
    amount: Decimal
    verification_level: str
    allowed: bool
    reason: str
    created_at: datetime


class AccountBlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    reason: str
    is_active: bool
    blocked_at: datetime
    unblocked_at: datetime | None
