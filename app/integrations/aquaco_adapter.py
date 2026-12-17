
import xml.etree.ElementTree as ET

import httpx

from app.integrations.biller_adapter import BillerAdapter
from app.integrations.timeout_policy import execute_with_timeout

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"


class AquaCoAdapter(BillerAdapter):
    def __init__(self, client: httpx.Client):
        self.client = client

    def _create_soap_request(self, operation, fields):
        envelope = ET.Element(f"{{{SOAP_NS}}}Envelope")
        body = ET.SubElement(envelope, f"{{{SOAP_NS}}}Body")
        operation_element = ET.SubElement(body, operation)

        for key, value in fields.items():
            element = ET.SubElement(operation_element, key)
            element.text = str(value)

        return ET.tostring(envelope, encoding="utf-8")

    def _parse_soap_response(self, response, expected_operation):
        response.raise_for_status()

        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise ValueError("Invalid AquaCo SOAP response") from exc

        if root.tag != f"{{{SOAP_NS}}}Envelope":
            raise ValueError("Invalid AquaCo SOAP response")

        body = root.find(f"{{{SOAP_NS}}}Body")

        if body is None or len(body) != 1:
            raise ValueError("Invalid AquaCo SOAP response")

        response_element = body[0]

        if response_element.tag != f"{expected_operation}Response":
            raise ValueError("Invalid AquaCo SOAP response")

        return {
            child.tag.split("}")[-1]: child.text
            for child in response_element
        }

    @staticmethod
    def _normalize_status(data, is_status_query=False):
        if is_status_query:
            raw_status = data.get("PaymentStatus") or data.get("Status")
        else:
            raw_status = data.get("Status")

        status = str(raw_status or "").upper()

        status_mapping = {
            "SUCCESS": "COMPLETED",
            "COMPLETED": "COMPLETED",
            "FAILED": "FAILED",
            "ERROR": "FAILED",
            "PENDING": "PENDING",
            "ACCEPTED": "PENDING",
            "UNKNOWN": "UNKNOWN",
        }

        normalized = status_mapping.get(status, "UNKNOWN")

        result = {
            **data,
            "status": normalized,
            "provider_ref": data.get("PaymentReference"),
        }

        if normalized == "FAILED":
            result["reason"] = (
                data.get("Message")
                or data.get("ErrorCode")
                or "AQUACO_PAYMENT_FAILED"
            )

        return result

    def inquire_bill(self, fields):
        request_xml = self._create_soap_request(
            "GetWaterBill",
            {"AccountNumber": fields["account_number"]},
        )

        response = execute_with_timeout(
            lambda timeout: self.client.post(
                "/soap",
                content=request_xml,
                headers={"Content-Type": "text/xml"},
                timeout=timeout,
            ),
            "AquaCo bill inquiry",
        )

        return self._parse_soap_response(response, "GetWaterBill")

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
            raise ValueError("AquaCo requires bill_reference")

        request_xml = self._create_soap_request(
            "PayWaterBill",
            {
                "PaymentReference": payment_ref,
                "BillReference": bill_reference,
                "Amount": amount,
            },
        )

        response = execute_with_timeout(
            lambda timeout: self.client.post(
                "/soap",
                content=request_xml,
                headers={"Content-Type": "text/xml"},
                timeout=timeout,
            ),
            "AquaCo payment",
        )

        data = self._parse_soap_response(response, "PayWaterBill")

        return self._normalize_status(data)

    def query_status(
        self,
        *,
        biller_code: str,
        payment_ref: str,
    ):
        request_xml = self._create_soap_request(
            "GetPaymentStatus",
            {"PaymentReference": payment_ref},
        )

        response = execute_with_timeout(
            lambda timeout: self.client.post(
                "/soap",
                content=request_xml,
                headers={"Content-Type": "text/xml"},
                timeout=timeout,
            ),
            "AquaCo status query",
        )

        data = self._parse_soap_response(
            response,
            "GetPaymentStatus",
        )

        return self._normalize_status(
            data,
            is_status_query=True,
        )

