from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import DomainEvent, event_bus
from app.modules.biller_catalog.repository import biller_repository
from app.modules.fees.models import FeeRule, Promotion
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
            "internet": InternetFeeStrategy(),
        }
        self.processed_payments: dict[str, dict] = {}

    def create_promotion(
        self,
        db: Session,
        biller_id: int,
        starts_at: datetime,
        ends_at: datetime,
    ) -> Promotion:
        biller = biller_repository.get_biller(db, biller_id)

        if biller is None:
            raise ValueError("Biller not found")

        if not biller.is_active:
            raise ValueError("Cannot create promotion for inactive biller")

        if ends_at <= starts_at:
            raise ValueError("Promotion end date must be after start date")

        starts_utc = starts_at.astimezone(timezone.utc).replace(tzinfo=None)
        ends_utc = ends_at.astimezone(timezone.utc).replace(tzinfo=None)

        promotion = Promotion(
            biller_id=biller_id,
            starts_at=starts_utc,
            ends_at=ends_utc,
            is_active=True,
        )
        db.add(promotion)
        db.commit()
        db.refresh(promotion)

        event_bus.publish(
            DomainEvent(
                event_type="PromotionCreated",
                producer="fees",
                correlation_id=str(biller_id),
                payload={
                    "promotion_id": promotion.id,
                    "biller_id": promotion.biller_id,
                    "starts_at": promotion.starts_at.isoformat(),
                    "ends_at": promotion.ends_at.isoformat(),
                },
            )
        )

        return promotion

    def has_active_promotion(self, db: Session, biller_id: int | None) -> bool:
        if biller_id is None:
            return False

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        stmt = select(Promotion).where(
            Promotion.biller_id == biller_id,
            Promotion.is_active.is_(True),
            Promotion.starts_at <= now,
            Promotion.ends_at >= now,
        )
        return db.scalar(stmt) is not None

    def get_fee_rule(self, db: Session, service_type: str) -> FeeRule | None:
        return db.scalar(
            select(FeeRule).where(
                FeeRule.service_type == service_type.strip().lower(),
                FeeRule.is_active.is_(True),
            )
        )

    def calculate_fee(
        self,
        db: Session,
        service_type: str,
        amount: Decimal,
        biller_id: int | None = None,
    ) -> dict:
        normalized_type = service_type.strip().lower()
        rule = self.get_fee_rule(db, normalized_type)
        strategy = self.strategies.get(normalized_type)

        if rule is None and strategy is None:
            raise ValueError("Unsupported service type")

        if self.has_active_promotion(db, biller_id):
            fee = Decimal("0.00")
        elif rule is not None:
            fee = (rule.fixed_fee + (amount * rule.percentage_rate)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            fee = strategy.calculate(amount)

        return {
            "bill_amount": amount,
            "fee_amount": fee,
            "total_amount": amount + fee,
        }

    def calculate_commission(
        self,
        db: Session,
        fee_amount: Decimal,
        payment_status: str,
        commission_rate: Decimal = Decimal("0.40"),
    ) -> dict:
        if payment_status.strip().lower() != "completed":
            commission = Decimal("0.00")
        else:
            commission = (fee_amount * commission_rate).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

        return {
            "fee_amount": fee_amount,
            "commission_rate": commission_rate,
            "commission_amount": commission,
        }

    def handle_payment_event(self, event: DomainEvent) -> dict:
        if event.event_type not in ("PaymentCompleted", "PaymentFailed"):
            raise ValueError("Unsupported payment event")

        payload = event.payload
        required_fields = {"payment_ref", "user_id", "agent_id"}

        if not required_fields.issubset(payload):
            raise ValueError("Missing required payment event fields")

        payment_ref = payload["payment_ref"]

        if payment_ref in self.processed_payments:
            return self.processed_payments[payment_ref]

        if event.event_type == "PaymentFailed":
            result = {
                "payment_ref": payment_ref,
                "user_id": payload["user_id"],
                "agent_id": payload["agent_id"],
                "status": "Failed",
                "commission_amount": Decimal("0.00"),
            }
        else:
            if "fee_amount" not in payload:
                raise ValueError("Missing fee_amount field")

            fee_amount = Decimal(str(payload["fee_amount"]))
            commission_rate = Decimal(str(payload.get("commission_rate", "0.40")))

            if not fee_amount.is_finite() or fee_amount < 0:
                raise ValueError("Invalid fee amount")

            if (
                not commission_rate.is_finite()
                or commission_rate < 0
                or commission_rate > 1
            ):
                raise ValueError("Invalid commission rate")

            if payload["agent_id"] is None:
                commission_amount = Decimal("0.00")
            else:
                commission_amount = (fee_amount * commission_rate).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

            result = {
                "payment_ref": payment_ref,
                "user_id": payload["user_id"],
                "agent_id": payload["agent_id"],
                "status": "Completed",
                "fee_amount": fee_amount,
                "commission_rate": commission_rate,
                "commission_amount": commission_amount,
            }

        self.processed_payments[payment_ref] = result
        return result


fee_service = FeeService()

event_bus.subscribe("PaymentCompleted", fee_service.handle_payment_event)
event_bus.subscribe("PaymentFailed", fee_service.handle_payment_event)
