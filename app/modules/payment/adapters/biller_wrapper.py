from dataclasses import dataclass
from decimal import Decimal


@dataclass
class PaymentBillerResponse:
    status: str  # COMPLETED | FAILED | PENDING | UNKNOWN
    provider_ref: str | None = None
    reason: str | None = None


class BillerClientWrapper:
    """Wraps Member 3's biller adapters (send_payment/query_status) for PayBillCommand."""

    def __init__(self, biller_adapter):
        self.biller_adapter = biller_adapter

    def pay(
        self,
        biller_code: str,
        amount: Decimal,
        payment_ref: str,
        bill_reference: str | None = None,
        mobile_number: str | None = None,
    ) -> PaymentBillerResponse:
        try:
            raw = self.biller_adapter.send_payment(
                biller_code=biller_code,
                amount=amount,
                payment_ref=payment_ref,
                bill_reference=bill_reference,
                mobile_number=mobile_number,
            )
            return self._normalize(raw)
        except (TimeoutError, ConnectionError) as exc:
            # Never auto-fail or release hold on timeout after dispatch
            return PaymentBillerResponse(status="UNKNOWN", reason=str(exc) or "UPSTREAM_TIMEOUT")

    def query_status(self, biller_code: str, payment_ref: str) -> PaymentBillerResponse:
        try:
            raw = self.biller_adapter.query_status(
                biller_code=biller_code,
                payment_ref=payment_ref,
            )
            return self._normalize(raw)
        except (TimeoutError, ConnectionError) as exc:
            return PaymentBillerResponse(status="UNKNOWN", reason=str(exc) or "STATUS_QUERY_TIMEOUT")

    @staticmethod
    def _normalize(raw) -> PaymentBillerResponse:
        if isinstance(raw, dict):
            status = str(raw.get("status", "UNKNOWN")).upper()
            provider_ref = raw.get("provider_ref")
            reason = raw.get("reason")
        else:
            status = str(getattr(raw, "status", "UNKNOWN")).upper()
            provider_ref = getattr(raw, "provider_ref", None)
            reason = getattr(raw, "reason", None)

        if status not in ("COMPLETED", "FAILED", "PENDING", "UNKNOWN"):
            status = "UNKNOWN"
        return PaymentBillerResponse(status=status, provider_ref=provider_ref, reason=reason)
