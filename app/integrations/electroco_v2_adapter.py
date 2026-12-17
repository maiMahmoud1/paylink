
import hashlib
import hmac
import json
from decimal import Decimal
from time import time

import httpx

from app.integrations.biller_adapter import BillerAdapter
from app.integrations.timeout_policy import execute_with_timeout


class ElectroCoV2Adapter(BillerAdapter):
    def __init__(
        self,
        client: httpx.Client,
        api_key: str,
        secret_key: str,
        clock=time,
    ):
        self.client = client
        self.api_key = api_key
        self.secret_key = secret_key
        self.clock = clock

    def _send_request(self, method, path, payload=None):
        timestamp = str(int(self.clock()))

        body = (
            json.dumps(payload, separators=(",", ":")).encode()
            if payload is not None
            else b""
        )

        message = (
            f"{method}\n{path}\n{timestamp}\n"
        ).encode() + body

        signature = hmac.new(
            self.secret_key.encode(),
            message,
            hashlib.sha256,
        ).hexdigest()

        headers = {
            "X-Key-Id": self.api_key,
            "X-Timestamp": timestamp,
            "X-Signature": signature,
        }

        if payload is not None:
            headers["Content-Type"] = "application/json"

        response = execute_with_timeout(
            lambda timeout: self.client.request(
                method,
                path,
                content=body,
                headers=headers,
                timeout=timeout,
            ),
            f"ElectroCo V2 {method} {path}",
        )

        response.raise_for_status()
        return response.json()

    def inquire_bill(self, fields):
        return self._send_request(
            "POST",
            "/api/v2/inquiries",
            {"meter_id": fields["meter_number"]},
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
        if not bill_reference:
            raise ValueError("ElectroCo V2 requires bill_reference")

        amount_egp = Decimal(str(amount))

        if not amount_egp.is_finite() or amount_egp <= 0:
            raise ValueError("Payment amount must be positive and finite")

        amount_piasters = amount_egp * 100

        if amount_piasters != amount_piasters.to_integral_value():
            raise ValueError("Amount cannot have more than two decimal places")

        payload = {
            "payment_id": payment_ref,
            "bill_id": bill_reference,
            "amount_piasters": int(amount_piasters),
        }

        result = self._send_request(
            "POST",
            "/api/v2/payments",
            payload,
        )

        return {
            **result,
            "status": self._normalize_status(result.get("status")),
            "provider_ref": result.get("payment_id", payment_ref),
        }

    def query_status(
        self,
        *,
        biller_code: str,
        payment_ref: str,
    ):
        result = self._send_request(
            "GET",
            f"/api/v2/payments/{payment_ref}",
        )

        return {
            **result,
            "status": self._normalize_status(result.get("status")),
            "provider_ref": result.get("payment_id", payment_ref),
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
