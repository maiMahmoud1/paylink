
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from app.core.events import DomainEvent, event_bus
from app.modules.biller_catalog.repository import biller_repository
from app.modules.fees.strategies import (
    FixedFeeStrategy,
    InternetFeeStrategy,
    MobileFeeStrategy,
)


class FeeService:

    def __init__(self):
        self.strategies = {
            "electricity": FixedFeeStrategy(),
            "water": FixedFeeStrategy(),
            "mobile": MobileFeeStrategy(),
            "internet": InternetFeeStrategy()
        }
        self.promotions = []
        self.next_promotion_id = 1
        self.processed_payments = {}

    def create_promotion(self, biller_id, starts_at, ends_at):
        biller = biller_repository.get_biller(biller_id)

        if biller is None:
            raise ValueError("Biller not found")

        if not biller["is_active"]:
            raise ValueError("Cannot create promotion for inactive biller")

        if ends_at <= starts_at:
            raise ValueError("Promotion end date must be after start date")

        promotion = {
            "id": self.next_promotion_id,
            "biller_id": biller_id,
            "starts_at": starts_at,
            "ends_at": ends_at,
            "is_active": True
        }

        self.promotions.append(promotion)
        self.next_promotion_id += 1

        event_bus.publish(
            DomainEvent(
                event_type="PromotionCreated",
                producer="fees",
                payload={
                    "promotion_id": promotion["id"],
                    "biller_id": promotion["biller_id"],
                    "starts_at": promotion["starts_at"].isoformat(),
                    "ends_at": promotion["ends_at"].isoformat()
                }
            )
        )

        return promotion

    def has_active_promotion(self, biller_id):
        if biller_id is None:
            return False

        now = datetime.now(UTC)

        return any(
            promotion["biller_id"] == biller_id
            and promotion["is_active"]
            and promotion["starts_at"] <= now <= promotion["ends_at"]
            for promotion in self.promotions
        )

    def calculate_fee(
        self,
        service_type: str,
        amount: Decimal,
        biller_id: int | None = None
    ):
        strategy = self.strategies.get(service_type.lower())

        if strategy is None:
            raise ValueError("Unsupported service type")

        if self.has_active_promotion(biller_id):
            fee = Decimal("0.00")
        else:
            fee = strategy.calculate(amount)

        return {
            "bill_amount": amount,
            "fee_amount": fee,
            "total_amount": amount + fee
        }

    def calculate_commission(
        self,
        fee_amount: Decimal,
        payment_status: str,
        commission_rate: Decimal = Decimal("0.40")
    ):
        if payment_status.lower() != "completed":
            commission = Decimal("0.00")
        else:
            commission = (
                fee_amount * commission_rate
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return {
            "fee_amount": fee_amount,
            "commission_rate": commission_rate,
            "commission_amount": commission
        }

    def handle_payment_event(self, event):
        if event.event_type not in ("PaymentCompleted", "PaymentFailed"):
            raise ValueError("Unsupported payment event")

        payload = event.payload

        required_fields = {"payment_id", "user_id", "agent_id"}

        if not required_fields.issubset(payload):
            raise ValueError("Missing required payment event fields")

        payment_id = payload["payment_id"]

        if payment_id in self.processed_payments:
            return self.processed_payments[payment_id]

        if event.event_type == "PaymentFailed":
            result = {
                "payment_id": payment_id,
                "user_id": payload["user_id"],
                "agent_id": payload["agent_id"],
                "payment_status": "failed",
                "commission_amount": Decimal("0.00")
            }

        else:
            if "fee_amount" not in payload or "commission_rate" not in payload:
                raise ValueError("Missing commission fields")

            fee_amount = Decimal(str(payload["fee_amount"]))
            commission_rate = Decimal(str(payload["commission_rate"]))

            if not fee_amount.is_finite() or fee_amount < 0:
                raise ValueError("Invalid fee amount")

            if (
                not commission_rate.is_finite()
                or commission_rate < 0
                or commission_rate > 1
            ):
                raise ValueError("Invalid commission rate")

            commission = self.calculate_commission(
                fee_amount,
                "completed",
                commission_rate
            )

            commission_amount = commission["commission_amount"]

            if payload["agent_id"] is None:
                commission_amount = Decimal("0.00")

            result = {
                "payment_id": payment_id,
                "user_id": payload["user_id"],
                "agent_id": payload["agent_id"],
                "payment_status": "completed",
                "fee_amount": fee_amount,
                "commission_rate": commission_rate,
                "commission_amount": commission_amount
            }

        self.processed_payments[payment_id] = result
        return result


fee_service = FeeService()

event_bus.subscribe("PaymentCompleted", fee_service.handle_payment_event)
event_bus.subscribe("PaymentFailed", fee_service.handle_payment_event)
