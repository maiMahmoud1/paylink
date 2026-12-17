import csv
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Payment, ReconciliationItem, AuditLog


def reconcile_csv(
    db: Session,
    file_path: str,
    biller_id: int,
    batch_ref: str,
    actor_user_id: int | None = None,
):
    checked = matched = 0
    item_ids = []
    settlement_refs: set[str] = set()

    with open(file_path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        required = {"payment_ref", "status", "amount"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError("Settlement CSV must contain payment_ref,status,amount")

        for row in reader:
            checked += 1
            payment_ref = row["payment_ref"].strip()
            settlement_status = row["status"].strip()
            settlement_refs.add(payment_ref)

            try:
                biller_amount = Decimal(str(row["amount"])).quantize(Decimal("0.01"))
            except (InvalidOperation, TypeError):
                raise ValueError(f"Invalid settlement amount for {payment_ref}")

            payment = db.scalar(
                select(Payment).where(Payment.payment_ref == payment_ref)
            )

            # 1) Exact match
            if payment:
                paylink_amount = Decimal(str(payment.total_amount)).quantize(Decimal("0.01"))
                if payment.state == settlement_status and paylink_amount == biller_amount:
                    matched += 1
                    continue

                if payment.state == "Unknown" and settlement_status.lower() in {"completed", "settled", "paid"}:
                    payment.state = "Completed"
                    db.add(
                        AuditLog(
                            actor_user_id=actor_user_id,
                            action_type="RECONCILE_UNKNOWN_COMPLETED",
                            entity_type="payment",
                            entity_id=str(payment.id),
                            reason=f"Found in settlement batch {batch_ref}; marked Completed",
                        )
                    )
                 
                    matched += 1
                    continue

                paylink_status = payment.state
                if payment.state != settlement_status:
                    mismatch_type = "STATUS_MISMATCH"
                else:
                    mismatch_type = "AMOUNT_MISMATCH"
            else:
                paylink_status = "MISSING"
                paylink_amount = None
                mismatch_type = "MISSING_IN_PAYLINK"

            item = ReconciliationItem(
                biller_id=biller_id,
                batch_ref=batch_ref,
                payment_ref=payment_ref,
                biller_amount=biller_amount,
                paylink_amount=paylink_amount,
                paylink_status=paylink_status,
                mismatch_type=mismatch_type,
                status="open",
            )
            db.add(item)
            db.flush()
            item_ids.append(item.id)

    
    unknown_payments = db.scalars(
        select(Payment).where(Payment.state == "Unknown")
    ).all()
    for payment in unknown_payments:
        if payment.payment_ref not in settlement_refs:
            payment.state = "Failed"
            db.add(
                AuditLog(
                    actor_user_id=actor_user_id,
                    action_type="RECONCILE_UNKNOWN_FAILED",
                    entity_type="payment",
                    entity_id=str(payment.id),
                    reason=f"Missing from settlement batch {batch_ref}; marked Failed",
                )
            )
        
            item = ReconciliationItem(
                biller_id=biller_id,
                batch_ref=batch_ref,
                payment_ref=payment.payment_ref,
                biller_amount=None,
                paylink_amount=Decimal(str(payment.total_amount)).quantize(Decimal("0.01")),
                paylink_status="Unknown",
                mismatch_type="MISSING_IN_SETTLEMENT",
                status="open",
            )
            db.add(item)
            db.flush()
            item_ids.append(item.id)

    db.commit()
    return {
        "checked": checked,
        "matched": matched,
        "mismatches": len(item_ids),
        "mismatch_ids": item_ids,
    }import csv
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
