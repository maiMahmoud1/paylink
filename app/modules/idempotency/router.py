from fastapi import APIRouter, HTTPException

from app.modules.idempotency.models import (
    IdempotencyRequest,
    IdempotencyResponse
)
from app.modules.idempotency.service import idempotency_service

router = APIRouter(prefix="/idempotency", tags=["Idempotency"])


@router.post("/check", response_model=IdempotencyResponse)
def check_idempotency(data: IdempotencyRequest):
    result = idempotency_service.process_request(
        data.user_id,
        data.idempotency_key,
        data.request_body
    )

    if result["status"] == "conflict":
        raise HTTPException(status_code=409, detail=result["message"])

    return result