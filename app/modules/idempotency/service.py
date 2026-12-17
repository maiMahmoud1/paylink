import hashlib
import json

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.idempotency.models import IdempotencyRecord


class IdempotencyService:
    def _get_record(
        self, db: Session, user_id: int, idempotency_key: str
    ) -> IdempotencyRecord | None:
        return db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        )

    def _evaluate_existing(
        self, record: IdempotencyRecord, request_hash: str
    ) -> dict:
        if record.request_hash != request_hash:
            return {
                "status": "conflict",
                "message": "Idempotency key already used with a different request",
                "result": {},
            }

        if record.status == "in_progress":
            return {
                "status": "in_progress",
                "message": "Request with this idempotency key is currently processing",
                "result": {},
            }

        return {
            "status": "duplicate",
            "message": "Request already processed. Returning original result",
            "result": record.response_body or {},
        }

    def process_request(
        self,
        db: Session,
        user_id: int,
        key: str,
        request_body: dict,
    ) -> dict:
        request_hash = self._generate_hash(request_body)
        existing = self._get_record(db, user_id, key)

        if existing is not None:
            return self._evaluate_existing(existing, request_hash)

        record = IdempotencyRecord(
            user_id=user_id,
            idempotency_key=key,
            request_hash=request_hash,
            status="in_progress",
            response_body=None,
        )

        try:
            db.add(record)
            db.commit()
            db.refresh(record)
        except IntegrityError:
            db.rollback()
            existing = self._get_record(db, user_id, key)
            if existing is not None:
                return self._evaluate_existing(existing, request_hash)
            raise

        result = {
            "payment_status": "initiated",
            "user_id": user_id,
            "request_body": request_body,
        }

        record.status = "completed"
        record.response_body = result
        db.commit()
        db.refresh(record)

        return {
            "status": "created",
            "message": "Request processed successfully",
            "result": result,
        }

    @staticmethod
    def _generate_hash(request_body: dict) -> str:
        normalized = json.dumps(
            request_body,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return hashlib.sha256(normalized.encode()).hexdigest()


idempotency_service = IdempotencyService()
