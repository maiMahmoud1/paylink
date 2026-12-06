from decimal import Decimal, InvalidOperation
from fastapi import FastAPI, HTTPException
app = FastAPI(title="ElectroCo Mock Server")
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