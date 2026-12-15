class PaymentState:
    name = "base"
    allowed = set()

    def transition(self, target: str):
        if target not in self.allowed:
            raise ValueError(f"Transition from {self.name} to {target} is not allowed")
        return STATE_TYPES[target]()

class Initiated(PaymentState):
    name = "initiated"
    allowed = {"funds_held", "rejected"}

class FundsHeld(PaymentState):
    name = "funds_held"
    allowed = {"sent_to_biller", "failed"}

class SentToBiller(PaymentState):
    name = "sent_to_biller"
    allowed = {"completed", "failed", "unknown"}

class Unknown(PaymentState):
    name = "unknown"
    allowed = {"completed", "failed"}

class Failed(PaymentState):
    name = "failed"
    allowed = {"refunded"}

class Completed(PaymentState):
    name = "completed"

class Rejected(PaymentState):
    name = "rejected"

class Refunded(PaymentState):
    name = "refunded"

STATE_TYPES = {
    state.name: state for state in [
        Initiated, FundsHeld, SentToBiller, Unknown,
        Failed, Completed, Rejected, Refunded
    ]
}

def state_for(name: str) -> PaymentState:
    try:
        return STATE_TYPES[name]()
    except KeyError:
        raise ValueError(f"Unknown payment state: {name}")
