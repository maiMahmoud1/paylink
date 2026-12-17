from threading import Lock

from .commands.base import PaymentContext


class InMemoryPaymentStore:
    """Keeps PaymentContext objects so provider callbacks can find their payment."""

    def __init__(self):
        self._payments: dict[str, PaymentContext] = {}
        self._lock = Lock()

    def save(self, ctx: PaymentContext) -> None:
        with self._lock:
            self._payments[ctx.payment_ref] = ctx

    def get(self, payment_ref: str) -> PaymentContext | None:
        with self._lock:
            return self._payments.get(payment_ref)
