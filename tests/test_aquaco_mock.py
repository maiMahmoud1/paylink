import copy
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

import mock_billers.aquaco.main as aquaco_main
from mock_billers.aquaco.main import PAYMENTS, WATER_BILLS, app

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(aquaco_main, "AQUACO_DELAY_MIN_SECONDS", 0)
    monkeypatch.setattr(aquaco_main, "AQUACO_DELAY_MAX_SECONDS", 0)
    original_bills = copy.deepcopy(WATER_BILLS)
    WATER_BILLS.clear()
    WATER_BILLS.update(copy.deepcopy(original_bills))
    PAYMENTS.clear()
    with TestClient(app) as test_client:
        yield test_client
    WATER_BILLS.clear()
    WATER_BILLS.update(original_bills)
    PAYMENTS.clear()


def create_soap_request(operation, fields):
    envelope = ET.Element(f"{{{SOAP_NS}}}Envelope")
    body = ET.SubElement(envelope, f"{{{SOAP_NS}}}Body")
    operation_element = ET.SubElement(body, operation)

    for key, value in fields.items():
        element = ET.SubElement(operation_element, key)
        element.text = str(value)

    return ET.tostring(envelope, encoding="utf-8")


def get_response_data(response):
    root = ET.fromstring(response.content)

    for element in root.iter():
        if element.tag.endswith("Response"):
            return {
                child.tag.split("}")[-1]: child.text
                for child in element
            }

    return {}


def test_get_water_bill_successfully(client):
    request_xml = create_soap_request(
        "GetWaterBill",
        {"AccountNumber": "12345"}
    )

    response = client.post(
        "/soap",
        content=request_xml,
        headers={"Content-Type": "text/xml"}
    )

    data = get_response_data(response)

    assert response.status_code == 200
    assert data["Status"] == "SUCCESS"
    assert data["WaterAccount"] == "12345"
    assert data["BillReference"] == "WATER-001"
    assert data["Amount"] == "250.00"
    assert data["Currency"] == "EGP"


def test_get_water_bill_unknown_account(client):
    request_xml = create_soap_request(
        "GetWaterBill",
        {"AccountNumber": "99999"}
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert response.status_code == 200
    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC001"


def test_get_water_bill_missing_account(client):
    request_xml = create_soap_request(
        "GetWaterBill",
        {}
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC001"


def test_make_payment_successfully(client):
    request_xml = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-001",
            "BillReference": "WATER-001",
            "Amount": "250.00"
        }
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert response.status_code == 200
    assert data["Status"] == "SUCCESS"
    assert data["PaymentReference"] == "PAY-TEST-001"
    assert data["RemainingAmount"] == "0.00"


def test_payment_exceeds_remaining_amount(client):
    request_xml = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-002",
            "BillReference": "WATER-002",
            "Amount": "450.00"
        }
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC006"


def test_payment_with_unknown_bill(client):
    request_xml = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-003",
            "BillReference": "UNKNOWN-BILL",
            "Amount": "100.00"
        }
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC004"


def test_payment_with_missing_fields(client):
    request_xml = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-004"
        }
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC002"


def test_duplicate_payment_returns_previous_result(client):
    fields = {
        "PaymentReference": "PAY-TEST-005",
        "BillReference": "WATER-001",
        "Amount": "100.00"
    }

    request_xml = create_soap_request("PayWaterBill", fields)

    first_response = client.post("/soap", content=request_xml)
    second_response = client.post("/soap", content=request_xml)

    first_data = get_response_data(first_response)
    second_data = get_response_data(second_response)

    assert first_data["Status"] == "SUCCESS"
    assert second_data == first_data
    assert WATER_BILLS["12345"]["remaining_amount"] == "150.00"


def test_duplicate_reference_with_different_data(client):
    first_request = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-006",
            "BillReference": "WATER-001",
            "Amount": "100.00"
        }
    )

    second_request = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-006",
            "BillReference": "WATER-001",
            "Amount": "150.00"
        }
    )

    client.post("/soap", content=first_request)
    response = client.post("/soap", content=second_request)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC003"
    assert WATER_BILLS["12345"]["remaining_amount"] == "150.00"


def test_get_payment_status_successfully(client):
    payment_request = create_soap_request(
        "PayWaterBill",
        {
            "PaymentReference": "PAY-TEST-007",
            "BillReference": "WATER-001",
            "Amount": "250.00"
        }
    )

    client.post("/soap", content=payment_request)

    status_request = create_soap_request(
        "GetPaymentStatus",
        {"PaymentReference": "PAY-TEST-007"}
    )

    response = client.post("/soap", content=status_request)
    data = get_response_data(response)

    assert data["Status"] == "SUCCESS"
    assert data["PaymentStatus"] == "COMPLETED"
    assert data["PaymentReference"] == "PAY-TEST-007"


def test_get_unknown_payment_status(client):
    request_xml = create_soap_request(
        "GetPaymentStatus",
        {"PaymentReference": "UNKNOWN-PAYMENT"}
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC008"


def test_get_payment_status_without_reference(client):
    request_xml = create_soap_request(
        "GetPaymentStatus",
        {}
    )

    response = client.post("/soap", content=request_xml)
    data = get_response_data(response)

    assert data["Status"] == "ERROR"
    assert data["ErrorCode"] == "AC007"


def test_invalid_xml(client):
    response = client.post(
        "/soap",
        content="<soap:Envelope><soap:Body>",
        headers={"Content-Type": "text/xml"}
    )

    assert response.status_code == 400
    assert response.text == "Invalid XML"


def test_missing_soap_body(client):
    request_xml = b"""
    <soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    </soap:Envelope>
    """

    response = client.post("/soap", content=request_xml)

    assert response.status_code == 400
    assert response.text == "Invalid SOAP Body"


def test_unsupported_operation(client):
    request_xml = create_soap_request(
        "UnknownOperation",
        {}
    )

    response = client.post("/soap", content=request_xml)

    assert response.status_code == 400
    assert response.text == "Unsupported SOAP operation"
