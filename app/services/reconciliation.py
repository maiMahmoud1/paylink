import csv
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import PaymentRecord, ReconciliationMismatch

def reconcile_csv(db: Session, file_path: str):
    checked = matched = 0
    mismatch_ids = []
    with open(file_path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        required = {"payment_reference", "status", "amount"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError("Settlement CSV must contain payment_reference,status,amount")
        for row in reader:
            checked += 1
            reference = row["payment_reference"].strip()
            settlement_status = row["status"].strip().lower()
            try:
                settlement_amount = Decimal(row["amount"]).quantize(Decimal("0.01"))
            except (InvalidOperation, TypeError):
                raise ValueError(f"Invalid settlement amount for {reference}")
            payment = db.scalar(select(PaymentRecord).where(
                PaymentRecord.payment_reference == reference
            ))
            if payment and payment.status.lower() == settlement_status and payment.amount == settlement_amount:
                matched += 1
                continue
            reason = "Payment missing in PayLink"
            paylink_status = "missing"
            paylink_amount = None
            if payment:
                paylink_status = payment.status
                paylink_amount = payment.amount
                reason = "Status mismatch" if payment.status.lower() != settlement_status else "Amount mismatch"
                if payment.status.lower() == settlement_status and payment.amount != settlement_amount:
                    reason = "Amount mismatch"
            mismatch = ReconciliationMismatch(
                payment_reference=reference,
                paylink_status=paylink_status,
                settlement_status=settlement_status,
                paylink_amount=paylink_amount,
                settlement_amount=settlement_amount,
                reason=reason
            )
            db.add(mismatch)
            db.flush()
            mismatch_ids.append(mismatch.id)
    db.commit()
    return {"checked": checked, "matched": matched, "mismatches": len(mismatch_ids), "mismatch_ids": mismatch_ids}
