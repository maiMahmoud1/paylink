from decimal import Decimal
import uuid

from app.db.session import SessionLocal
from app.modules.biller_catalog.models import Biller, Service
from app.modules.biller_catalog.service import biller_service
from app.modules.fees.service import fee_service
from app.modules.fraud.adapter import fraud_adapter
from app.modules.idempotency.service import idempotency_service


def test_adding_new_biller_works_without_code_changes():
    db = SessionLocal()
    unique_code = f"NEWBILL_{uuid.uuid4().hex[:6].upper()}"
    idem_key = f"idem-new-biller-{uuid.uuid4().hex}"
    test_user_id = 1

    biller = None
    service = None

    try:
        biller = biller_service.create_biller(
            db=db,
            name="Test New Utility Company",
            code=unique_code,
        )
        service = biller_service.create_service(
            db=db,
            biller_id=biller.id,
            name="New Utility Bill",
        )

        fetched_biller = db.query(Biller).filter(Biller.code == unique_code).first()
        assert fetched_biller is not None
        assert fetched_biller.is_active is True

        fetched_service = db.query(Service).filter(Service.id == service.id).first()
        assert fetched_service is not None
        assert fetched_service.is_active is True

        amount = Decimal("100.00")

        allowed, reason = fraud_adapter.validate(
            db=db,
            user_id=test_user_id,
            biller_code=fetched_biller.code,
            amount=amount,
        )
        assert allowed is True, f"Fraud check rejected unexpectedly: {reason}"

        fee_result = fee_service.calculate_fee(
            db=db,
            biller_id=fetched_biller.id,
            service_type="fixed",
            amount=amount,
        )
        assert fee_result is not None

        payload = {
            "biller_code": fetched_biller.code,
            "service_id": fetched_service.id,
            "amount": str(amount),
        }
        idem_result = idempotency_service.process_request(
            db=db,
            user_id=test_user_id,
            key=idem_key,
            request_body=payload,
        )
        assert idem_result is not None

    finally:
        if service is not None:
            db.delete(service)
        if biller is not None:
            db.delete(biller)
        db.commit()
        db.close()
