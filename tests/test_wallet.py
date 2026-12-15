from decimal import Decimal
import pytest
from app.services.wallet import create_account, top_up, place_hold, capture_hold, release_hold

def setup_account(db):
    account = create_account(db, "Test Customer", "customer@example.com", "customer", "basic")
    top_up(db, account.id, Decimal("100.00"), "TOPUP-001")
    return account

def test_top_up_and_hold_move_balances(db):
    account = setup_account(db)
    wallet = place_hold(db, account.id, Decimal("30.00"), "PAY-001")
    assert wallet.available_balance == Decimal("70.00")
    assert wallet.held_balance == Decimal("30.00")

def test_insufficient_balance_does_not_make_wallet_negative(db):
    account = setup_account(db)
    with pytest.raises(ValueError, match="Insufficient"):
        place_hold(db, account.id, Decimal("101.00"), "PAY-002")
    wallet = account.wallet
    db.refresh(wallet)
    assert wallet.available_balance == Decimal("100.00")
    assert wallet.held_balance == Decimal("0.00")

def test_capture_consumes_held_amount(db):
    account = setup_account(db)
    place_hold(db, account.id, Decimal("25.00"), "PAY-003")
    wallet = capture_hold(db, "PAY-003")
    assert wallet.available_balance == Decimal("75.00")
    assert wallet.held_balance == Decimal("0.00")

def test_release_returns_held_amount(db):
    account = setup_account(db)
    place_hold(db, account.id, Decimal("25.00"), "PAY-004")
    wallet = release_hold(db, "PAY-004")
    assert wallet.available_balance == Decimal("100.00")
    assert wallet.held_balance == Decimal("0.00")

def test_hold_cannot_be_captured_twice(db):
    account = setup_account(db)
    place_hold(db, account.id, Decimal("25.00"), "PAY-005")
    capture_hold(db, "PAY-005")
    with pytest.raises(ValueError, match="not active"):
        capture_hold(db, "PAY-005")
