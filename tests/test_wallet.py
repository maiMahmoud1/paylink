from decimal import Decimal

import pytest

from app.services.wallet import (
    capture_hold,
    create_user,
    get_wallet_balances,
    hold_funds,
    release_hold,
    top_up,
)


def setup_user(db):
    user = create_user(
        db,
        full_name="Test Customer",
        email="customer@example.com",
        phone="01000000000",
        password_hash="hashed_pw",
        role="customer",
        verification_level="basic",
    )
    top_up(db, user.id, Decimal("100.00"), "TOPUP-001")
    return user


def test_top_up_and_hold_move_balances(db):
    user = setup_user(db)
    hold_funds(db, user.id, Decimal("30.00"), "PAY-001")
    available, held = get_wallet_balances(db, user.wallet.id)
    assert available == Decimal("70.00")
    assert held == Decimal("30.00")


def test_insufficient_balance_does_not_make_wallet_negative(db):
    user = setup_user(db)
    with pytest.raises(ValueError, match="Insufficient"):
        hold_funds(db, user.id, Decimal("101.00"), "PAY-002")
    available, held = get_wallet_balances(db, user.wallet.id)
    assert available == Decimal("100.00")
    assert held == Decimal("0.00")


def test_capture_consumes_held_amount(db):
    user = setup_user(db)
    hold_id = hold_funds(db, user.id, Decimal("25.00"), "PAY-003")
    capture_hold(db, hold_id)
    available, held = get_wallet_balances(db, user.wallet.id)
    assert available == Decimal("75.00")
    assert held == Decimal("0.00")


def test_release_returns_held_amount(db):
    user = setup_user(db)
    hold_id = hold_funds(db, user.id, Decimal("25.00"), "PAY-004")
    release_hold(db, hold_id)
    available, held = get_wallet_balances(db, user.wallet.id)
    assert available == Decimal("100.00")
    assert held == Decimal("0.00")


def test_hold_cannot_be_captured_twice(db):
    user = setup_user(db)
    hold_id = hold_funds(db, user.id, Decimal("25.00"), "PAY-005")
    capture_hold(db, hold_id)
    with pytest.raises(ValueError, match="not active"):
        capture_hold(db, hold_id)
