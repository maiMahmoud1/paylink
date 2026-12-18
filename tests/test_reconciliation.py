from decimal import Decimal

from app.models import Payment, User
from app.services.reconciliation import reconcile_csv


def test_settlement_status_mismatch_is_reported(db, tmp_path):
    user = User(
        full_name="Test User",
        email="recon@test.com",
        phone="01000000001",
        password_hash="hashed_pw",
        role="customer",
        verification_level="basic",
    )
    db.add(user)
    db.flush()

    db.add(
        Payment(
            payment_ref="PAY-007",
            user_id=user.id,
            bill_amount=Decimal("50.00"),
            fee_amount=Decimal("0.00"),
            total_amount=Decimal("50.00"),
            state="Failed",
        )
    )
    db.commit()

    csv_file = tmp_path / "settlement.csv"
    csv_file.write_text(
        "payment_ref,status,amount\nPAY-007,Completed,50.00\n",
        encoding="utf-8",
    )

    result = reconcile_csv(db, str(csv_file), biller_id=1, batch_ref="BATCH-001")
    assert result["checked"] == 1
    assert result["mismatches"] == 1
