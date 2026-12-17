from pydantic import BaseModel, Field


class IdempotencyRequest(BaseModel):
    user_id: int
    idempotency_key: str = Field(min_length=1)
    request_body: dict


class IdempotencyResponse(BaseModel):
    status: str
    message: str
    result: dict