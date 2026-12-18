from decimal import Decimal
from threading import RLock

from .callback_handler import PaymentCallbackHandler
from .commands.base import PaymentContext
from .commands.pay_bill_command import PayBillCommand
from .invoker import PaymentCommandInvoker
from .store import InMemoryPaymentStore

# TopUpNet callback vocabulary (Member 3) -> PaymentCallbackHandler vocabulary (Member 4)
TOPUPNET_STATUS_MAP = {
    "success": "COMPLETED",
    "failed": "FAILED",
}

TOPUPNET_TRANSACTION_PREFIX = "TOPUP-"


class PaymentConflictError(ValueError):
    """Raised when a payment reference is reused with different data."""




def payment_ref_from_topupnet_transaction(transaction_id: str) -> str:
    """TopUpNet transaction ids are TOPUP-<payment_ref> (see TopUpNetAdapter)."""
    if transaction_id.startswith(TOPUPNET_TRANSACTION_PREFIX):
        return transaction_id[len(TOPUPNET_TRANSACTION_PREFIX):]
    return transaction_id


class PaymentService:
    """Ties Member 4's command/callback flow to Member 3's biller adapters."""

    def __init__(
        self,
        *,
        fraud_client,
        fee_client,
        wallet_client,
        biller_client,
        event_bus,
        audit_repo=None,
        store: InMemoryPaymentStore | None = None,
    ):
        self.fraud_client = fraud_client
        self.fee_client = fee_client
        self.wallet_client = wallet_client
        self.biller_client = biller_client
        self.event_bus = event_bus
        self.store = store or InMemoryPaymentStore()
        self.invoker = PaymentCommandInvoker(audit_repo=audit_repo)
        self.callback_handler = PaymentCallbackHandler(wallet_client, event_bus)
        # Callbacks must not interleave with a payment that is still being dispatched.
        self._lock = RLock()

    def pay_bill(
        self,
        *,
        payment_ref: str,
        user_id: int,
        biller_code: str,
        amount: Decimal,
        bill_reference: str | None = None,
        mobile_number: str | None = None,
    ) -> PaymentContext:
        ctx = PaymentContext(
            payment_ref=payment_ref,
            user_id=user_id,
            biller_code=biller_code,
            amount=Decimal(str(amount)),
            bill_reference=bill_reference,
            mobile_number=mobile_number,
        )
        command = PayBillCommand(
            context=ctx,
            fraud_client=self.fraud_client,
            fee_client=self.fee_client,
            wallet_client=self.wallet_client,
            biller_client=self.biller_client,
            event_bus=self.event_bus,
        )
        with self._lock:
            existing = self.store.get(payment_ref)
            if existing is not None:
                same_request = (
                    existing.user_id == ctx.user_id
                    and existing.biller_code == ctx.biller_code
                    and existing.amount == ctx.amount
                    and existing.bill_reference == ctx.bill_reference
                    and existing.mobile_number == ctx.mobile_number
                )
                if not same_request:
                    raise PaymentConflictError(
                        "Payment reference already used with different payment data"
                    )
                return existing

            self.store.save(ctx)
            return self.invoker.run(command)

    def handle_topupnet_callback(self, transaction_id: str, status: str) -> PaymentContext | None:
        """Applies a TopUpNet webhook to the matching payment. Returns None if the payment is unknown."""
        payment_ref = payment_ref_from_topupnet_transaction(transaction_id)
        normalized = TOPUPNET_STATUS_MAP.get(status.strip().lower(), "UNKNOWN")
        reason = "TOPUPNET_CALLBACK_FAILED" if normalized == "FAILED" else None

        with self._lock:
            ctx = self.store.get(payment_ref)
            if ctx is None:
                return None
            return self.callback_handler.handle(ctx, normalized, reason)

    def reconcile(self, payment_ref: str) -> PaymentContext | None:
        """Asks the biller for the final status of a Pending/Unknown payment (lost or late callback)."""
        with self._lock:
            ctx = self.store.get(payment_ref)
            if ctx is None:
                return None
            if ctx.status not in ("Pending", "Unknown"):
                return ctx

            response = self.biller_client.query_status(ctx.biller_code, ctx.payment_ref)
            if response.status in ("COMPLETED", "FAILED"):
                return self.callback_handler.handle(ctx, response.status, response.reason)
            return ctx


_payment_service: PaymentService | None = None


def set_payment_service(service: PaymentService | None) -> None:
    global _payment_service
    _payment_service = service


def get_payment_service() -> PaymentService | None:
    return _payment_service
