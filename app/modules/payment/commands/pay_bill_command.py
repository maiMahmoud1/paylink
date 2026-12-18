from decimal import Decimal

from app.core.events import build_payment_event

from .base import PaymentCommand, PaymentContext


class PayBillCommand(PaymentCommand):
    def __init__(self, context: PaymentContext, fraud_client, fee_client, wallet_client, biller_client, event_bus):
        self.ctx = context
        self.fraud_client = fraud_client
        self.fee_client = fee_client
        self.wallet_client = wallet_client
        self.biller_client = biller_client
        self.event_bus = event_bus

    def execute(self) -> PaymentContext:
        self.fraud_client.validate(self.ctx.user_id, self.ctx.biller_code, self.ctx.amount)

        self.ctx.fee_amount = Decimal(
            str(self.fee_client.calculate_fee(self.ctx.biller_code, self.ctx.amount))
        )
        if hasattr(self.fee_client, "calculate_commission"):
            self.ctx.commission_amount = Decimal(
                str(self.fee_client.calculate_commission(
                    self.ctx.biller_code, self.ctx.amount, "completed"
                ))
            )
        else:
            self.ctx.commission_amount = Decimal("0.00")

        total_debit = self.ctx.amount + self.ctx.fee_amount
        self.ctx.hold_id = self.wallet_client.hold_funds(
            user_id=self.ctx.user_id,
            amount=total_debit,
            payment_ref=self.ctx.payment_ref,
        )
        self.ctx.status = "FundsHeld"

        self.ctx.status = "SentToBiller"
        response = self.biller_client.pay(
            biller_code=self.ctx.biller_code,
            amount=self.ctx.amount,
            payment_ref=self.ctx.payment_ref,
            bill_reference=self.ctx.bill_reference,
            mobile_number=self.ctx.mobile_number,
        )

        if response.status == "COMPLETED":
            self.wallet_client.capture_hold(self.ctx.hold_id)
            self.ctx.status = "Completed"
            self._publish_event("PaymentCompleted")
            return self.ctx

        if response.status == "PENDING":
            self.ctx.status = "Pending"
            return self.ctx

        if response.status == "UNKNOWN":
            self.ctx.status = "Unknown"
            return self.ctx

        self.ctx.failure_reason = response.reason or "BILLER_ERROR"
        return self.compensate()

    def compensate(self) -> PaymentContext:
        if (
            self.ctx.hold_id
            and not self.ctx.hold_released
            and self.ctx.status in ("FundsHeld", "SentToBiller")
        ):
            self.wallet_client.release_hold(self.ctx.hold_id)
            self.ctx.hold_released = True

        if self.ctx.status != "Failed":
            self.ctx.status = "Failed"
            self._publish_event("PaymentFailed")

        return self.ctx

    def _publish_event(self, event_type: str) -> None:
        event = build_payment_event(
            event_type=event_type,
            payment_ref=self.ctx.payment_ref,
            user_id=self.ctx.user_id,
            biller_code=self.ctx.biller_code,
            amount=self.ctx.amount,
            fee_amount=self.ctx.fee_amount,
            commission_amount=self.ctx.commission_amount,
            status=self.ctx.status,
        )
        self.event_bus.publish(event)
