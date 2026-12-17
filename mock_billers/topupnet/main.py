import logging
from decimal import Decimal, InvalidOperation

from fastapi import FastAPI, HTTPException, Request


logger = logging.getLogger(__name__)

app = FastAPI(title="TopUpNet Mock Server")

TOPUPS = {}
PROCESSED_CALLBACKS = {}


def reset_data():
    TOPUPS.clear()
    PROCESSED_CALLBACKS.clear()


@app.post("/api/v1/topups")
async def create_topup(request: Request):
    try:
        data = await request.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON",
        ) from exc

    payment_reference = data.get("payment_reference")
    mobile_number = data.get("mobile_number")
    raw_amount = data.get("amount_egp")

    if not payment_reference or not mobile_number or raw_amount is None:
        raise HTTPException(
            status_code=400,
            detail="Missing required fields",
        )

    try:
        amount = Decimal(str(raw_amount))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid amount",
        ) from exc

    if (
        not amount.is_finite()
        or not Decimal("5") <= amount <= Decimal("10000")
        or amount.as_tuple().exponent < -2
    ):
        raise HTTPException(
            status_code=400,
            detail="Amount must be between 5 and 10000 EGP with at most two decimal places",
        )

    if not isinstance(mobile_number, str) or not mobile_number.strip():
        raise HTTPException(
            status_code=400,
            detail="Invalid mobile number",
        )

    if payment_reference in TOPUPS:
        existing = TOPUPS[payment_reference]

        if (
            existing["mobile_number"] != mobile_number
            or existing["amount_egp"] != amount
        ):
            raise HTTPException(
                status_code=409,
                detail="Payment reference reused with different data",
            )

        return {
            "payment_reference": payment_reference,
            "transaction_id": existing["transaction_id"],
            "status": "accepted",
        }

    transaction_id = f"TOPUP-{payment_reference}"

    TOPUPS[payment_reference] = {
        "transaction_id": transaction_id,
        "payment_reference": payment_reference,
        "mobile_number": mobile_number,
        "amount_egp": amount,
        "status": "accepted",
    }

    return {
        "payment_reference": payment_reference,
        "transaction_id": transaction_id,
        "status": "accepted",
    }


@app.get("/api/v1/topups/{transaction_id}")
async def get_topup_status(transaction_id: str):
    for topup in TOPUPS.values():
        if topup["transaction_id"] == transaction_id:
            return {
                "transaction_id": transaction_id,
                "payment_reference": topup["payment_reference"],
                "status": topup["status"],
            }

    raise HTTPException(
        status_code=404,
        detail="Top-up transaction not found",
    )


@app.post("/mock/callbacks")
async def simulate_callback(request: Request):
    try:
        data = await request.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON",
        ) from exc

    callback_id = data.get("callback_id")
    transaction_id = data.get("transaction_id")
    callback_status = data.get("status")

    if not callback_id or not transaction_id or not callback_status:
        raise HTTPException(
            status_code=400,
            detail="Missing callback fields",
        )

    if callback_status not in {"success", "failed"}:
        raise HTTPException(
            status_code=400,
            detail="Callback status must be success or failed",
        )

    topup = next(
        (
            item
            for item in TOPUPS.values()
            if item["transaction_id"] == transaction_id
        ),
        None,
    )

    if topup is None:
        raise HTTPException(
            status_code=404,
            detail="Top-up transaction not found",
        )

    callback_data = {
        "transaction_id": transaction_id,
        "status": callback_status,
    }

    if callback_id in PROCESSED_CALLBACKS:
        if PROCESSED_CALLBACKS[callback_id] != callback_data:
            raise HTTPException(
                status_code=409,
                detail="Callback ID reused with different data",
            )

        logger.warning("Duplicate callback ignored: %s", callback_id)

        return {
            "status": "duplicate_ignored",
            "callback_id": callback_id,
        }

    if topup["status"] in {"success", "failed"}:
        if topup["status"] != callback_status:
            raise HTTPException(
                status_code=409,
                detail="Transaction already has a different final status",
            )

    PROCESSED_CALLBACKS[callback_id] = callback_data
    topup["status"] = callback_status

    return {
        "status": "processed",
        "callback_id": callback_id,
        "transaction_id": transaction_id,
        "payment_status": callback_status,
    }