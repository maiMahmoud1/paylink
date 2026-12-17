from dataclasses import dataclass
from decimal import Decimal

import httpx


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
        except (TimeoutError, ConnectionError, httpx.TransportError) as exc:
            # Never auto-fail or release hold on timeout/network error after dispatch
            return PaymentBillerResponse(status="UNKNOWN", reason=str(exc) or "UPSTREAM_TIMEOUT")
        except httpx.HTTPStatusError as exc:
            return self._from_http_error(exc)

    def query_status(self, biller_code: str, payment_ref: str) -> PaymentBillerResponse:
        try:
            raw = self.biller_adapter.query_status(
                biller_code=biller_code,
                payment_ref=payment_ref,
            )
            return self._normalize(raw)
        except (TimeoutError, ConnectionError, httpx.TransportError) as exc:
            return PaymentBillerResponse(status="UNKNOWN", reason=str(exc) or "STATUS_QUERY_TIMEOUT")
        except httpx.HTTPStatusError as exc:
            # A failed status query never proves the payment failed.
            return PaymentBillerResponse(
                status="UNKNOWN",
                reason=f"STATUS_QUERY_HTTP_{exc.response.status_code}",
            )

    @staticmethod
    def _from_http_error(exc: httpx.HTTPStatusError) -> PaymentBillerResponse:
        code = exc.response.status_code
        if code >= 500:
            # Server-side error: the biller may or may not have processed it.
            return PaymentBillerResponse(status="UNKNOWN", reason=f"BILLER_HTTP_{code}")
        # 4xx: the biller explicitly rejected the request.
        return PaymentBillerResponse(status="FAILED", reason=f"BILLER_HTTP_{code}")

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
