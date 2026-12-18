from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Biller(Base):
    __tablename__ = "billers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    protocol: Mapped[str] = mapped_column(String(50), default="default", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    services: Mapped[list["BillerService"]] = relationship(
        back_populates="biller", cascade="all, delete-orphan"
    )


class BillerService(Base):
    __tablename__ = "biller_services"
    __table_args__ = (
        UniqueConstraint("biller_id", "name", name="uq_biller_service_name"),
        CheckConstraint("min_amount >= 0", name="ck_service_min_nonnegative"),
        CheckConstraint("max_amount > 0", name="ck_service_max_positive"),
        CheckConstraint("max_amount >= min_amount", name="ck_service_range_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    biller_id: Mapped[int] = mapped_column(ForeignKey("billers.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    service_type: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    required_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    min_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    max_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    biller: Mapped[Biller] = relationship(back_populates="services")


class BillerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=50)
    protocol: str = Field(default="default", max_length=50)


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    service_type: str = Field(default="general", min_length=2, max_length=50)
    required_fields: list[str]
    min_amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    max_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class BillerStatusUpdate(BaseModel):
    is_active: bool


class ServiceStatusUpdate(BaseModel):
    is_active: bool


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    biller_id: int
    name: str
    service_type: str
    required_fields: list[str]
    min_amount: Decimal
    max_amount: Decimal
    is_active: bool


class BillerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str
    protocol: str
    is_active: bool
    services: list[ServiceOut] = []
