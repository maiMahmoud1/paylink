import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Wallet
from app.services import wallet as wallet_service

DATABASE_URL = os.getenv("PAYLINK_TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="Set PAYLINK_TEST_DATABASE_URL to run PostgreSQL concurrency test",
)


def test_two_simultaneous_holds_cannot_overdraw_wallet():
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    suffix = uuid4().hex[:12]
    payment_refs = [f"CONCURRENCY-A-{suffix}", f"CONCURRENCY-B-{suffix}"]

    try:
        with Session() as db:
            user = wallet_service.create_user(
                db,
                full_name="Concurrency Test",
                email=f"concurrency-{suffix}@example.com",
                phone=f"01{suffix[:9]}",
                password_hash="test-password",
            )
            user_id = user.id
            wallet_service.top_up(db, user_id, Decimal("100.00"), f"TOPUP-{suffix}")

        barrier = Barrier(2)

        def attempt_hold(payment_ref):
            barrier.wait(timeout=10)
            with Session() as db:
                try:
                    hold_id = wallet_service.hold_funds(
                        db, user_id, Decimal("80.00"), payment_ref
                    )
                    return ("success", hold_id)
                except ValueError as exc:
                    return ("rejected", str(exc))

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt_hold, payment_refs))

        assert sum(result[0] == "success" for result in results) == 1
        assert sum(result[0] == "rejected" for result in results) == 1

        with Session() as db:
            wallet = db.query(Wallet).filter_by(user_id=user_id).one()
            available, held = wallet_service.get_wallet_balances(db, wallet.id)

        assert available == Decimal("20.00")
        assert held == Decimal("80.00")

    finally:
        engine.dispose()
