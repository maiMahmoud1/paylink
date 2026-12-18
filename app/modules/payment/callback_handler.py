from app.core.events import build_payment_event


class PaymentCallbackHandler:
    def __init__(self, wallet_client, event_bus):
        self.wallet_client = wallet_client
        self.event_bus = event_bus

    def handle(self, ctx, status, reason=None):
        normalized = status.strip().upper()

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

    def _publish_event(self, ctx, event_type):
        event = build_payment_event(
            event_type=event_type,
            payment_ref=ctx.payment_ref,
            user_id=ctx.user_id,
            biller_code=ctx.biller_code,
            amount=ctx.amount,
            fee_amount=ctx.fee_amount,
            commission_amount=ctx.commission_amount,
            status=ctx.status,
        )
        self.event_bus.publish(event)
