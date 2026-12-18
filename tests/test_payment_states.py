import pytest

from app.services.payment_states import state_for


def test_valid_payment_state_transition():
    state = state_for("Initiated").transition("FundsHeld")
    assert state.name == "FundsHeld"


def test_invalid_payment_state_transition_is_rejected():
    with pytest.raises(ValueError):
        state_for("Completed").transition("Failed")


def test_unknown_can_be_resolved():
    assert state_for("Unknown").transition("Failed").name == "Failed"
