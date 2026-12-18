from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str
    phone: str = Field(min_length=6, max_length=30)
    password_hash: str = Field(min_length=6, max_length=255)
    role: str = Field(default="customer", pattern="^(customer|admin|biller_agent)$")
    verification_level: str = Field(default="basic", pattern="^(basic|verified)$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    phone: str
    role: str
    verification_level: str
    is_blocked: bool


class WalletOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    currency: str
    available_balance: Decimal
    held_balance: Decimal


class MoneyRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    reference: str = Field(min_length=3, max_length=100)


class HoldRequest(MoneyRequest):
    pass


class ReconciliationOut(BaseModel):
    checked: int
    matched: int
    mismatches: int
    mismatch_ids: list[int]
