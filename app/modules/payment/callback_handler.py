import uuid
from datetime import UTC, datetime

from .commands.base import PaymentContext


class PaymentCallbackHandler:
    """Idempotent handler for asynchronous provider callbacks (e.g., /api/v1/webhooks/topupnet)."""

    def __init__(self, wallet_client, event_bus):
        self.wallet_client = wallet_client
        self.event_bus = event_bus

    def handle(self, ctx: PaymentContext, status: str, reason: str | None = None) -> PaymentContext:
        normalized = status.strip().upper()

        # Idempotency guard: ignore duplicate callbacks for finalized payments
        if ctx.status in ("Completed", "Failed"):
            return ctx

        if normalized == "COMPLETED":
            if ctx.hold_id:
                self.wallet_client.capture_hold(ctx.hold_id)
            ctx.status = "Completed"
            ctx.failure_reason = None
            self._publish_event(ctx, "PaymentCompleted")
            return ctx

        if normalized == "FAILED":
            if ctx.hold_id and not ctx.hold_released:
                self.wallet_client.release_hold(ctx.hold_id)
                ctx.hold_released = True
            ctx.status = "Failed"
            ctx.failure_reason = reason or "CALLBACK_FAILED"
            self._publish_event(ctx, "PaymentFailed")
            return ctx

        if normalized == "PENDING":
            ctx.status = "Pending"
            return ctx

        ctx.status = "Unknown"
        if reason:
            ctx.failure_reason = reason
        return ctx

    def _publish_event(self, ctx: PaymentContext, event_type: str) -> None:
        self.event_bus.publish(
            {
                "eventId": str(uuid.uuid4()),
                "eventType": event_type,
                "occurredAt": datetime.now(UTC).isoformat(),
                "paymentRef": ctx.payment_ref,
                "billReference": ctx.bill_reference,
                "mobileNumber": ctx.mobile_number,
                "userId": ctx.user_id,
                "billerCode": ctx.biller_code,
                "amount": f"{ctx.amount:.2f}",
                "feeAmount": f"{ctx.fee_amount:.2f}",
                "commissionAmount": f"{ctx.commission_amount:.2f}",
                "status": ctx.status,
                "failureReason": ctx.failure_reason,
            }
        )
