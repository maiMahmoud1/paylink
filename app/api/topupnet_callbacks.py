
import logging
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.modules.payment.service import get_payment_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/webhooks", tags=["TopUpNet"])

PROCESSED_CALLBACKS = {}
CALLBACKS_LOCK = Lock()


class TopUpNetCallback(BaseModel):
    callback_id: str
    transaction_id: str
    status: Literal["success", "failed"]


@router.post("/topupnet")
def receive_topupnet_callback(callback: TopUpNetCallback):
    callback_data = {
        "transaction_id": callback.transaction_id,
        "status": callback.status,
    }

    payment_status = None

    with CALLBACKS_LOCK:
        existing = PROCESSED_CALLBACKS.get(callback.callback_id)

        if existing is not None:
            if existing != callback_data:
                raise HTTPException(
                    status_code=409,
                    detail="Callback ID reused with different data",
                )

            logger.warning(
                "Duplicate TopUpNet callback ignored: %s",
                callback.callback_id,
            )

            return {
                "status": "duplicate_ignored",
                "callback_id": callback.callback_id,
            }

        # Integration with Member 4: apply the callback to the matching payment
        # (capture hold on success, release hold on failure, publish event).
        # This runs BEFORE the callback is marked processed, so if it raises the
        # provider's retry is not wrongly dropped as a duplicate.
        service = get_payment_service()
        if service is not None:
            ctx = service.handle_topupnet_callback(
                callback.transaction_id,
                callback.status,
            )
            if ctx is not None:
                payment_status = ctx.status
            else:
                logger.warning(
                    "TopUpNet callback for unknown payment: %s",
                    callback.transaction_id,
                )

        PROCESSED_CALLBACKS[callback.callback_id] = callback_data

    logger.info(
        "TopUpNet callback received: %s, transaction: %s, status: %s",
        callback.callback_id,
        callback.transaction_id,
        callback.status,
    )

    response = {
        "status": "received",
        "callback_id": callback.callback_id,
        "transaction_id": callback.transaction_id,
    }

    if payment_status is not None:
        response["payment_status"] = payment_status

    return response


def reset_callbacks():
    with CALLBACKS_LOCK:
        PROCESSED_CALLBACKS.clear()
