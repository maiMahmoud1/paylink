import uuid
from datetime import UTC, datetime
from decimal import Decimal

from .base import PaymentCommand, PaymentContext


class PayBillCommand(PaymentCommand):
    def __init__(self, context: PaymentContext, fraud_client, fee_client, wallet_client, biller_client, event_bus):
        self.ctx = context
        self.fraud_client = fraud_client      # Member 2 adapter
        self.fee_client = fee_client          # Member 2 adapter
        self.wallet_client = wallet_client    # Member 1 fake/client
        self.biller_client = biller_client  # Member 3 wrapper/fake
        self.event_bus = event_bus          # ADR-002 Event Bus

    def execute(self) -> PaymentContext:
        # 1. Fraud check (Member 2)
        self.fraud_client.validate(self.ctx.user_id, self.ctx.biller_code, self.ctx.amount)

        # 2. Fee & commission calculation (Member 2)
        self.ctx.fee_amount = Decimal(str(self.fee_client.calculate_fee(self.ctx.biller_code, self.ctx.amount)))
        if hasattr(self.fee_client, "calculate_commission"):
            self.ctx.commission_amount = Decimal(
                str(self.fee_client.calculate_commission(self.ctx.biller_code, self.ctx.amount, "completed"))
            )
        else:
            self.ctx.commission_amount = Decimal("0.00")

        # 3. Hold funds in wallet: AVAILABLE -> HELD (Member 1)
        total_debit = self.ctx.amount + self.ctx.fee_amount
        self.ctx.hold_id = self.wallet_client.hold_funds(
            user_id=self.ctx.user_id,
            amount=total_debit,
            payment_ref=self.ctx.payment_ref,
        )
        self.ctx.status = "FundsHeld"

        # 4. Dispatch payment to biller adapter/wrapper (Member 3)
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

        # Biller failed/rejected (e.g., Hard Case #3: AquaCo failure)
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
        self.event_bus.publish(
            {
                "eventId": str(uuid.uuid4()),
                "eventType": event_type,
                "occurredAt": datetime.now(UTC).isoformat(),
                "paymentRef": self.ctx.payment_ref,
                "billReference": self.ctx.bill_reference,
                "mobileNumber": self.ctx.mobile_number,
                "userId": self.ctx.user_id,
                "billerCode": self.ctx.biller_code,
                "amount": f"{self.ctx.amount:.2f}",
                "feeAmount": f"{self.ctx.fee_amount:.2f}",
                "commissionAmount": f"{self.ctx.commission_amount:.2f}",
                "status": self.ctx.status,
                "failureReason": self.ctx.failure_reason,
            }
        )
