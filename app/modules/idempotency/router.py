from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.idempotency.models import IdempotencyRequest, IdempotencyResponse
from app.modules.idempotency.service import idempotency_service

router = APIRouter(prefix="/idempotency", tags=["Idempotency"])


@router.post("/check", response_model=IdempotencyResponse)
def check_idempotency(data: IdempotencyRequest, db: Session = Depends(get_db)):
    result = idempotency_service.process_request(
        db,
        data.user_id,
        data.idempotency_key,
        data.request_body,
    )

    if result["status"] in ("conflict", "in_progress"):
        raise HTTPException(status_code=409, detail=result["message"])

    return result
