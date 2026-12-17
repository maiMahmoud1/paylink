
import xml.etree.ElementTree as ET

import httpx
import pytest

from app.integrations.aquaco_adapter import AquaCoAdapter

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"


def create_soap_response(operation, fields):
    envelope = ET.Element(f"{{{SOAP_NS}}}Envelope")
    body = ET.SubElement(envelope, f"{{{SOAP_NS}}}Body")
    response_element = ET.SubElement(body, f"{operation}Response")

    for key, value in fields.items():
        element = ET.SubElement(response_element, key)
        element.text = str(value)

    return ET.tostring(envelope, encoding="utf-8")


def create_adapter(handler):
    transport = httpx.MockTransport(handler)
    client = httpx.Client(
        transport=transport,
        base_url="http://aquaco.test"
    )
    return AquaCoAdapter(client), client


def test_inquire_bill_successfully():
    response_xml = create_soap_response(
        "GetWaterBill",
        {
            "Status": "SUCCESS",
            "WaterAccount": "12345",
            "BillReference": "WATER-001",
            "Amount": "250.00",
            "Currency": "EGP"
        }
    )

    def handler(request):
        assert request.method == "POST"
        assert request.url.path == "/soap"
        assert request.headers["Content-Type"] == "text/xml"

        root = ET.fromstring(request.content)
        account = next(
            element.text
            for element in root.iter()
            if element.tag == "AccountNumber"
        )
        assert account == "12345"

        return httpx.Response(200, content=response_xml)

    adapter, client = create_adapter(handler)

    try:
        result = adapter.inquire_bill({"account_number": "12345"})
    finally:
        client.close()

    assert result["Status"] == "SUCCESS"
    assert result["BillReference"] == "WATER-001"
    assert result["Amount"] == "250.00"


def test_inquire_bill_returns_aquaco_error():
    response_xml = create_soap_response(
        "GetWaterBill",
        {
            "Status": "ERROR",
            "ErrorCode": "AC001",
            "Message": "Invalid water account"
        }
    )

    def handler(request):
        return httpx.Response(200, content=response_xml)

    adapter, client = create_adapter(handler)

    try:
        result = adapter.inquire_bill({"account_number": "99999"})
    finally:
        client.close()

    assert result["Status"] == "ERROR"
    assert result["ErrorCode"] == "AC001"


def test_send_payment_successfully():
    response_xml = create_soap_response(
        "PayWaterBill",
        {
            "Status": "SUCCESS",
            "PaymentReference": "PAY-001",
            "BillReference": "WATER-001",
            "PaidAmount": "250.00",
            "RemainingAmount": "0.00",
            "Message": "Payment successful"
        }
    )

    def handler(request):
        root = ET.fromstring(request.content)

        values = {
            element.tag: element.text
            for element in root.iter()
            if element.tag in {
                "PaymentReference",
                "BillReference",
                "Amount"
            }
        }

        assert values["PaymentReference"] == "PAY-001"
        assert values["BillReference"] == "WATER-001"
        assert values["Amount"] == "250.00"

        return httpx.Response(200, content=response_xml)

    adapter, client = create_adapter(handler)

    try:
        result = adapter.send_payment(
            biller_code="AQUACO",
            amount="250.00",
            payment_ref="PAY-001",
            bill_reference="WATER-001",
        )
    finally:
        client.close()

    assert result["Status"] == "SUCCESS"
    assert result["PaymentReference"] == "PAY-001"
    assert result["RemainingAmount"] == "0.00"


def test_query_status_successfully():
    response_xml = create_soap_response(
        "GetPaymentStatus",
        {
            "Status": "SUCCESS",
            "PaymentReference": "PAY-001",
            "BillReference": "WATER-001",
            "PaidAmount": "250.00",
            "PaymentStatus": "COMPLETED",
            "Message": "Payment completed successfully"
        }
    )

    def handler(request):
        root = ET.fromstring(request.content)
        reference = next(
            element.text
            for element in root.iter()
            if element.tag == "PaymentReference"
        )
        assert reference == "PAY-001"

        return httpx.Response(200, content=response_xml)

    adapter, client = create_adapter(handler)

    try:
        result = adapter.query_status(biller_code="AQUACO", payment_ref="PAY-001")
    finally:
        client.close()

    assert result["Status"] == "SUCCESS"
    assert result["PaymentStatus"] == "COMPLETED"


def test_http_error_is_raised():
    def handler(request):
        return httpx.Response(500, text="Server error")

    adapter, client = create_adapter(handler)

    try:
        with pytest.raises(httpx.HTTPStatusError):
            adapter.inquire_bill({"account_number": "12345"})
    finally:
        client.close()


def test_invalid_soap_response_is_rejected():
    def handler(request):
        return httpx.Response(200, content=b"<InvalidResponse/>")

    adapter, client = create_adapter(handler)

    try:
        with pytest.raises(ValueError, match="Invalid AquaCo SOAP response"):
            adapter.inquire_bill({"account_number": "12345"})
    finally:
        client.close()
