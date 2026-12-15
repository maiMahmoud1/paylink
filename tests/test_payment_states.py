import pytest
from app.services.payment_states import state_for

def test_valid_payment_state_transition():
    state = state_for("initiated").transition("funds_held")
    assert state.name == "funds_held"

def test_invalid_payment_state_transition_is_rejected():
    with pytest.raises(ValueError):
        state_for("completed").transition("failed")

def test_unknown_can_be_resolved():
    assert state_for("unknown").transition("failed").name == "failed"
