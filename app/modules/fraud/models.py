from decimal import Decimal

from pydantic import BaseModel, Field


class FraudCheckRequest(BaseModel):
    user_id: int
    amount: Decimal = Field(gt=0)
    verification_level: str = "basic"


class FraudCheckResponse(BaseModel):
    allowed: bool
    message: str