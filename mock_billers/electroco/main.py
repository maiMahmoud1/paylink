import hashlib
import hmac
import json
import time
from decimal import Decimal, InvalidOperation
from fastapi import FastAPI, HTTPException, Request
app = FastAPI(title="ElectroCo Mock Server")
V2_API_KEY = "electroco-test"
V2_SECRET_KEY = "test-secret"
V2_TIMESTAMP_TOLERANCE = 300
async def verify_v2_signature(request: Request):
    key_id = request.headers.get("X-Key-Id")
    timestamp = request.headers.get("X-Timestamp")
    signature = request.headers.get("X-Signature")

    if not key_id or not timestamp or not signature:
        raise HTTPException(
            status_code=401,
            detail="Missing authentication headers"
        )

    if not hmac.compare_digest(key_id, V2_API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Invalid API key"
        )

    try:
        request_time = int(timestamp)
    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid timestamp"
        )

    if abs(int(time.time()) - request_time) > V2_TIMESTAMP_TOLERANCE:
        raise HTTPException(
            status_code=401,
            detail="Expired timestamp"
        )

    body = await request.body()

    message = (
        f"{request.method}\n{request.url.path}\n{timestamp}\n"
    ).encode() + body

    expected_signature = hmac.new(
        V2_SECRET_KEY.encode(),
        message,
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(
            status_code=401,
            detail="Invalid signature"
        )
INVOICES = {
    "BILL-001": {
        "amount_egp": Decimal("350.00"),
        "status": "UNPAID"
    }
}
PAYMENTS = {}
@app.post("/api/v1/inquiries")
def inquire_bill(data: dict):
    meter_number = data.get("meter_number")
    if not meter_number:
        raise HTTPException(status_code=400,detail="meter_number is required")
    if meter_number != "123456789":
        raise HTTPException(
            status_code=404,
            detail={
                "code": "METER_NOT_FOUND",
                "message": "Meter number not found"
            }
        )

    return {
        "request_id": "REQ-001",
        "bill_reference": "BILL-001",
        "amount_egp": "350.00",
        "currency": "EGP",
        "status": "success"
    }

@app.post("/api/v1/payments")
def make_payment(data: dict):
    payment_reference = data.get("payment_reference")
    bill_reference = data.get("bill_reference")
    amount_egp = data.get("amount_egp")

    # 1. Check required fields
    if not payment_reference or not bill_reference or amount_egp is None:
        raise HTTPException(
            status_code=400,
            detail="payment_reference, bill_reference and amount_egp are required"
        )

    # 2. Convert amount to Decimal and validate it
    try:
        amount = Decimal(str(amount_egp))
    except (ValueError, TypeError, InvalidOperation):
        raise HTTPException(
            status_code=400,
            detail="Invalid payment amount"
        )

    if not amount.is_finite() or amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Payment amount must be positive and finite"
        )

    # 3. Check whether this payment reference was used before
    if payment_reference in PAYMENTS:
        previous_payment = PAYMENTS[payment_reference]

        previous_amount = Decimal(previous_payment["paid_amount_egp"])

        # Same reference must have the same bill and amount
        if (
            previous_payment["bill_reference"] != bill_reference
            or previous_amount != amount
        ):
            raise HTTPException(
                status_code=409,
                detail="Payment reference already used with different data"
            )

        # Same request: return the previous result
        return previous_payment

    # 4. Check whether the invoice exists
    invoice = INVOICES.get(bill_reference)

    if invoice is None:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found"
        )

    # 5. Check whether the invoice was already paid
    if invoice["status"] == "PAID":
        raise HTTPException(
            status_code=409,
            detail="Invoice has already been paid"
        )

    # 6. Check whether the amount matches the invoice
    if amount != invoice["amount_egp"]:
        raise HTTPException(
            status_code=400,
            detail="Payment amount does not match invoice amount"
        )

    # 7. Execute payment
    invoice["status"] = "PAID"

    result = {
        "payment_reference": payment_reference,
        "bill_reference": bill_reference,
        "status": "success",
        "paid_amount_egp": str(amount)
    }
    PAYMENTS[payment_reference] = result

    return result

@app.get("/api/v1/payments/{payment_reference}")
def query_payment_status(payment_reference: str):
    payment = PAYMENTS.get(payment_reference)

    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return payment

@app.post("/api/v2/inquiries")
async def inquire_bill_v2(request: Request):
    await verify_v2_signature(request)

    data = await request.json()
    meter_id = data.get("meter_id")

    if not meter_id:
        raise HTTPException(
            status_code=400,
            detail="meter_id is required"
        )

    if meter_id != "123456789":
        raise HTTPException(
            status_code=404,
            detail="Meter not found"
        )

    return {
        "request_id": "REQ-V2-001",
        "bill_id": "BILL-001",
        "amount_piasters": 35000,
        "currency": "EGP",
        "status": "success"
    }

@app.post("/api/v2/payments")
async def make_payment_v2(request: Request):
    await verify_v2_signature(request)

    data = await request.json()

    payment_id = data.get("payment_id")
    bill_id = data.get("bill_id")
    amount_piasters = data.get("amount_piasters")

    if not payment_id or not bill_id or amount_piasters is None:
        raise HTTPException(
            status_code=400,
            detail="payment_id, bill_id and amount_piasters are required"
        )

    if isinstance(amount_piasters, bool) or not isinstance(amount_piasters, int):
        raise HTTPException(
            status_code=400,
            detail="amount_piasters must be an integer"
        )

    if amount_piasters <= 0:
        raise HTTPException(
            status_code=400,
            detail="Payment amount must be positive"
        )

    amount_egp = Decimal(amount_piasters) / Decimal("100")

    if payment_id in PAYMENTS:
        previous_payment = PAYMENTS[payment_id]

        if (
            previous_payment["bill_reference"] != bill_id
            or Decimal(previous_payment["paid_amount_egp"]) != amount_egp
        ):
            raise HTTPException(
                status_code=409,
                detail="Payment ID already used with different data"
            )

        return {
            "payment_id": payment_id,
            "bill_id": bill_id,
            "status": "success",
            "amount_piasters": amount_piasters
        }

    invoice = INVOICES.get(bill_id)

    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if invoice["status"] == "PAID":
        raise HTTPException(status_code=409, detail="Invoice already paid")

    if amount_egp != invoice["amount_egp"]:
        raise HTTPException(status_code=400, detail="Amount mismatch")

    invoice["status"] = "PAID"

    PAYMENTS[payment_id] = {
        "payment_reference": payment_id,
        "bill_reference": bill_id,
        "status": "success",
        "paid_amount_egp": str(amount_egp)
    }

    return {
        "payment_id": payment_id,
        "bill_id": bill_id,
        "status": "success",
        "amount_piasters": amount_piasters
    }

@app.get("/api/v2/payments/{payment_id}")
async def query_payment_status_v2(
    payment_id: str,
    request: Request
):
    await verify_v2_signature(request)

    payment = PAYMENTS.get(payment_id)

    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return {
        "payment_id": payment_id,
        "bill_id": payment["bill_reference"],
        "status": payment["status"]
    }



