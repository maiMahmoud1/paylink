class PaymentState:
    name = "Base"
    allowed: set[str] = set()

    def transition(self, target: str) -> "PaymentState":
        if target not in self.allowed:
            raise ValueError(f"Transition from {self.name} to {target} is not allowed")
        return STATE_TYPES[target]()


class Initiated(PaymentState):
    name = "Initiated"
    allowed = {"FundsHeld", "Rejected"}


class FundsHeld(PaymentState):
    name = "FundsHeld"
    allowed = {"SentToBiller", "Failed"}


class SentToBiller(PaymentState):
    name = "SentToBiller"
    allowed = {"Completed", "Failed", "Unknown"}


class Unknown(PaymentState):
    name = "Unknown"
    allowed = {"Completed", "Failed"}


class Failed(PaymentState):
    name = "Failed"
    allowed = {"Refunded"}


class Completed(PaymentState):
    name = "Completed"


class Rejected(PaymentState):
    name = "Rejected"


class Refunded(PaymentState):
    name = "Refunded"


STATE_TYPES = {
    state.name: state
    for state in [
        Initiated,
        FundsHeld,
        SentToBiller,
        Unknown,
        Failed,
        Completed,
        Rejected,
        Refunded,
    ]
}


def state_for(name: str) -> PaymentState:
    try:
        return STATE_TYPES[name]()
    except KeyError:
        raise ValueError(f"Unknown payment state: {name}")
