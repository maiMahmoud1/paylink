from decimal import Decimal

from pydantic import BaseModel, Field


class BillerCreate(BaseModel):
    name: str
    code: str
    protocol: str = "default"


class ServiceCreate(BaseModel):
    name: str
    required_fields: list[str]
    min_amount: Decimal = Field(ge=0)
    max_amount: Decimal = Field(gt=0)


class BillerStatusUpdate(BaseModel):
    is_active: bool


class ServiceStatusUpdate(BaseModel):
    is_active: bool
