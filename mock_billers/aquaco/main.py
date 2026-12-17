from fastapi import FastAPI, Request, Response
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
import asyncio
import random
PAYMENTS = {}
AQUACO_DELAY_MIN_SECONDS = 2
AQUACO_DELAY_MAX_SECONDS = 4
app = FastAPI(title="AquaCo Mock Server")
SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
WATER_BILLS = {
    "12345": {
        "bill_reference": "WATER-001",
        "amount": "250.00",
        "remaining_amount": "250.00",
        "currency": "EGP"
    },
    "67890": {
        "bill_reference": "WATER-002",
        "amount": "400.00",
        "remaining_amount": "400.00",
        "currency": "EGP"
    }
}

def get_local_name(tag):
    return tag.split("}")[-1]


def create_soap_response(operation_name, data):
    
    envelope = ET.Element(f"{{{SOAP_NS}}}Envelope")
    body = ET.SubElement(envelope, f"{{{SOAP_NS}}}Body")

    response_element = ET.SubElement(
        body, f"{operation_name}Response"
    )

    for key, value in data.items():
        element = ET.SubElement(response_element, key)
        element.text = str(value)

    return ET.tostring(envelope, encoding="utf-8")

@app.post("/soap")
async def handle_soap_request(request: Request):

    xml_data = await request.body()

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return Response(
            content="Invalid XML",
            status_code=400
        )
    body = next(
        (element for element in root.iter()
         if get_local_name(element.tag) == "Body"),
        None
    )

    if body is None or len(body) == 0:
        return Response(
            content="Invalid SOAP Body",
            status_code=400
        )
    await asyncio.sleep(
    random.uniform(
        AQUACO_DELAY_MIN_SECONDS,
        AQUACO_DELAY_MAX_SECONDS
    )
   )
    operation = list(body)[0]
    operation_name = get_local_name(operation.tag)
    if operation_name == "GetWaterBill":
         account_number = next(
            (element.text for element in operation.iter()
        if get_local_name(element.tag) == "AccountNumber"),None)

         if not account_number:
                response_data = {
                "Status": "ERROR",
                "ErrorCode": "AC001",
                "Message": "Account number is required"
               }

         elif account_number not in WATER_BILLS:
            response_data = {
                "Status": "ERROR",
                "ErrorCode": "AC001",
                "Message": "Invalid water account"
            }

         else:
            bill = WATER_BILLS[account_number]

            response_data = {
                "Status": "SUCCESS",
                "WaterAccount": account_number,
                "BillReference": bill["bill_reference"],
                "Amount": bill["amount"],
                "Currency": bill["currency"]
            }

         response_xml = create_soap_response(
            "GetWaterBill",
            response_data
         )

         return Response(content=response_xml,media_type="text/xml")
    
    if operation_name == "PayWaterBill":
        payment_reference = next(
            (element.text for element in operation.iter()
             if get_local_name(element.tag) == "PaymentReference"),
            None
        )

        bill_reference = next(
            (element.text for element in operation.iter()
             if get_local_name(element.tag) == "BillReference"),
            None
        )

        amount_text = next(
            (element.text for element in operation.iter()
             if get_local_name(element.tag) == "Amount"),
            None
        )

        if not payment_reference or not bill_reference or not amount_text:
            response_data = {
                "Status": "ERROR",
                "ErrorCode": "AC002",
                "Message": "Missing payment information"
            }

        else:
            try:
                payment_amount = Decimal(amount_text)
            except (InvalidOperation, ValueError):
                payment_amount = Decimal("0")

            if payment_reference in PAYMENTS:
                previous_payment = PAYMENTS[payment_reference]

                if (
                    previous_payment["bill_reference"] == bill_reference
                    and previous_payment["amount"] == payment_amount
                ):
                    response_data = previous_payment["response"]

                else:
                    response_data = {
                        "Status": "ERROR",
                        "ErrorCode": "AC003",
                        "Message": "Payment reference already used"
                    }

            else:
                bill = next(
                    (item for item in WATER_BILLS.values()
                     if item["bill_reference"] == bill_reference),
                    None
                )

                if bill is None:
                    response_data = {
                        "Status": "ERROR",
                        "ErrorCode": "AC004",
                        "Message": "Bill not found"
                    }

                elif payment_amount <= 0:
                    response_data = {
                        "Status": "ERROR",
                        "ErrorCode": "AC005",
                        "Message": "Invalid payment amount"
                    }

                elif payment_amount > Decimal(bill["remaining_amount"]):
                    response_data = {
                        "Status": "ERROR",
                        "ErrorCode": "AC006",
                        "Message": "Payment exceeds remaining bill amount"
                    }

                else:
                    remaining = (
                        Decimal(bill["remaining_amount"]) - payment_amount
                    )

                    bill["remaining_amount"] = str(remaining)

                    response_data = {
                        "Status": "SUCCESS",
                        "PaymentReference": payment_reference,
                        "BillReference": bill_reference,
                        "PaidAmount": str(payment_amount),
                        "RemainingAmount": str(remaining),
                        "Message": "Payment successful"
                    }

                    PAYMENTS[payment_reference] = {
                        "bill_reference": bill_reference,
                        "amount": payment_amount,
                        "response": response_data
                    }

        response_xml = create_soap_response(
            "PayWaterBill",
            response_data
        )

        return Response(
            content=response_xml,
            media_type="text/xml"
        )
        # 7. Handle GetPaymentStatus
    if operation_name == "GetPaymentStatus":
        payment_reference = next(
            (element.text for element in operation.iter()
             if get_local_name(element.tag) == "PaymentReference"),
            None
        )

        if not payment_reference:
            response_data = {
                "Status": "ERROR",
                "ErrorCode": "AC007",
                "Message": "Payment reference is required"
            }

        elif payment_reference not in PAYMENTS:
            response_data = {
                "Status": "ERROR",
                "ErrorCode": "AC008",
                "Message": "Payment not found"
            }

        else:
            payment = PAYMENTS[payment_reference]

            response_data = {
                "Status": "SUCCESS",
                "PaymentReference": payment_reference,
                "BillReference": payment["bill_reference"],
                "PaidAmount": str(payment["amount"]),
                "PaymentStatus": "COMPLETED",
                "Message": "Payment completed successfully"
            }

        response_xml = create_soap_response(
            "GetPaymentStatus",
            response_data
        )

        return Response(
            content=response_xml,
            media_type="text/xml"
        )    
    return Response(
        content="Unsupported SOAP operation",
        status_code=400
    )
