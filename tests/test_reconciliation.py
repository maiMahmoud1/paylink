from decimal import Decimal
from app.models import PaymentRecord
from app.services.reconciliation import reconcile_csv

def test_settlement_status_mismatch_is_reported(db, tmp_path):
    db.add(PaymentRecord(payment_reference="PAY-007", status="failed", amount=Decimal("50.00")))
    db.commit()
    csv_file = tmp_path / "settlement.csv"
    csv_file.write_text(
        "payment_reference,status,amount\nPAY-007,completed,50.00\n",
        encoding="utf-8"
    )
    result = reconcile_csv(db, str(csv_file))
    assert result["checked"] == 1
    assert result["mismatches"] == 1
