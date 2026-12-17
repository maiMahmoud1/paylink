
from decimal import Decimal, InvalidOperation

import httpx

from app.integrations.biller_adapter import BillerAdapter
from app.integrations.timeout_policy import execute_with_timeout


class TopUpNetAdapter(BillerAdapter):
    def __init__(self, client: httpx.Client):
        self.client = client

    def inquire_bill(self, fields):
        raise NotImplementedError(
            "TopUpNet does not support bill inquiries"
        )

    def send_payment(
        self,
        *,
        biller_code: str,
        amount,
        payment_ref: str,
        bill_reference: str | None = None,
        mobile_number: str | None = None,
    ):
        try:
            topup_amount = Decimal(str(amount))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("Invalid top-up amount") from exc

        if (
            not topup_amount.is_finite()
            or not Decimal(5) <= topup_amount <= Decimal(10000)
        ):
            raise ValueError(
                "Top-up amount must be between 5 and 10000 EGP"
            )

        if topup_amount.as_tuple().exponent < -2:
            raise ValueError(
                "Amount cannot have more than two decimal places"
            )

        if not mobile_number:
            raise ValueError("Mobile number is required")

        if not payment_ref:
            raise ValueError("Payment reference is required")

        payload = {
            "payment_reference": payment_ref,
            "mobile_number": str(mobile_number),
            "amount_egp": format(topup_amount, ".2f"),
        }

        response = execute_with_timeout(
            lambda timeout: self.client.post(
                "/api/v1/topups",
                json=payload,
                timeout=timeout,
            ),
            "TopUpNet payment",
        )

        response.raise_for_status()
        result = response.json()

        return {
            **result,
            "status": self._normalize_status(result.get("status")),
            "provider_ref": result.get(
                "transaction_id",
                f"TOPUP-{payment_ref}",
            ),
        }

    def query_status(
        self,
        *,
        biller_code: str,
        payment_ref: str,
    ):
        transaction_id = (
            payment_ref
            if payment_ref.startswith("TOPUP-")
            else f"TOPUP-{payment_ref}"
        )

        response = execute_with_timeout(
            lambda timeout: self.client.get(
                f"/api/v1/topups/{transaction_id}",
                timeout=timeout,
            ),
            "TopUpNet status query",
        )

        response.raise_for_status()
        result = response.json()

        return {
            **result,
            "status": self._normalize_status(result.get("status")),
            "provider_ref": result.get(
                "transaction_id",
                transaction_id,
            ),
        }

    @staticmethod
    def _normalize_status(status):
        status = str(status or "").upper()

        status_mapping = {
            "SUCCESS": "COMPLETED",
            "COMPLETED": "COMPLETED",
            "FAILED": "FAILED",
            "ACCEPTED": "PENDING",
            "PENDING": "PENDING",
            "UNKNOWN": "UNKNOWN",
        }

        return status_mapping.get(status, "UNKNOWN")
