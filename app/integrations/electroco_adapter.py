from decimal import Decimal

import httpx

from app.integrations.biller_adapter import BillerAdapter
from app.integrations.timeout_policy import execute_with_timeout


class ElectroCoAdapter(BillerAdapter):
    def __init__(self, client: httpx.Client):
        self.client = client

    def inquire_bill(self, fields):
        response = execute_with_timeout(
            lambda timeout: self.client.post(
                "/api/v1/inquiries",
                json=fields,
                timeout=timeout,
            ),
            "ElectroCo V1 inquiry",
        )
        response.raise_for_status()
        return response.json()

    def send_payment(
        self,
        *,
        biller_code: str,
        amount,
        payment_ref: str,
        bill_reference: str | None = None,
        mobile_number: str | None = None,
    ):
        if not bill_reference:
            raise ValueError("ElectroCo requires bill_reference")

        payment_data = {
            "payment_reference": payment_ref,
            "bill_reference": bill_reference,
            "amount_egp": str(Decimal(str(amount))),
        }

        response = execute_with_timeout(
            lambda timeout: self.client.post(
                "/api/v1/payments",
                json=payment_data,
                timeout=timeout,
            ),
            "ElectroCo V1 payment",
        )
        response.raise_for_status()

        result = response.json()

        return {
            **result,
            "status": self._normalize_status(result.get("status")),
            "provider_ref": result.get("payment_reference", payment_ref),
        }

    def query_status(
        self,
        *,
        biller_code: str,
        payment_ref: str,
    ):
        response = execute_with_timeout(
            lambda timeout: self.client.get(
                f"/api/v1/payments/{payment_ref}",
                timeout=timeout,
            ),
            "ElectroCo V1 status query",
        )
        response.raise_for_status()

        result = response.json()

        return {
            **result,
            "status": self._normalize_status(result.get("status")),
            "provider_ref": result.get("payment_reference", payment_ref),
        }

    @staticmethod
    def _normalize_status(status):
        status = str(status or "").upper()

        status_mapping = {
            "SUCCESS": "COMPLETED",
            "COMPLETED": "COMPLETED",
            "FAILED": "FAILED",
            "PENDING": "PENDING",
            "ACCEPTED": "PENDING",
            "UNKNOWN": "UNKNOWN",
        }

        return status_mapping.get(status, "UNKNOWN")
