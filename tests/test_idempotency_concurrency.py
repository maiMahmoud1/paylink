from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import uuid

import pytest

from app.db.session import SessionLocal
from app.modules.idempotency.models import IdempotencyRecord
from app.modules.idempotency.service import idempotency_service


def _run_concurrent_request(user_id: int, key: str, payload: dict):
    db = SessionLocal()
    try:
        return idempotency_service.process_request(
            db=db,
            user_id=user_id,
            key=key,
            request_body=payload,
        )
    except Exception as exc:
        return exc
    finally:
        db.close()


def test_concurrent_same_key_same_payload_no_duplicates():
    user_id = 9991
    key = f"idem-conc-{uuid.uuid4().hex}"
    payload = {
        "biller_code": "ELEC01",
        "amount": str(Decimal("100.00")),
        "account_number": "123456789",
    }

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [
            executor.submit(_run_concurrent_request, user_id, key, payload)
            for _ in range(5)
        ]
        results = [f.result() for f in futures]

    db = SessionLocal()
    try:
        records = (
            db.query(IdempotencyRecord)
            .filter(
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.idempotency_key == key,
            )
            .all()
        )
        assert len(records) == 1
        assert all(not isinstance(r, Exception) for r in results)
    finally:
        db.query(IdempotencyRecord).filter(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.idempotency_key == key,
        ).delete()
        db.commit()
        db.close()


def test_same_key_different_payload_returns_conflict():
    user_id = 9992
    key = f"idem-diff-{uuid.uuid4().hex}"
    payload_1 = {
        "biller_code": "ELEC01",
        "amount": "100.00",
    }
    payload_2 = {
        "biller_code": "ELEC01",
        "amount": "250.00",
    }

    db = SessionLocal()
    try:
        idempotency_service.process_request(
            db=db,
            user_id=user_id,
            key=key,
            request_body=payload_1,
        )

        with pytest.raises(Exception):
            idempotency_service.process_request(
                db=db,
                user_id=user_id,
                key=key,
                request_body=payload_2,
            )
    finally:
        db.query(IdempotencyRecord).filter(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.idempotency_key == key,
        ).delete()
        db.commit()
        db.close()
