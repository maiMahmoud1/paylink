from fastapi import FastAPI

from app.api.routes import router as accounts_wallet_router
from app.api.topupnet_callbacks import router as topupnet_callbacks_router
from app.database import Base, engine
from app.modules.biller_catalog import models as biller_catalog_models
from app.modules.biller_catalog.router import router as biller_catalog_router
from app.modules.fees import models as fees_models
from app.modules.fees.router import router as fees_router
from app.modules.fraud import models as fraud_models
from app.modules.fraud.router import router as fraud_router
from app.modules.idempotency.router import router as idempotency_router
from app.modules.payment.router import router as payment_router

app = FastAPI(
    title="PayLink",
    description="Bill Payment and Digital Wallet System",
    version="2.0.0",
)

app.include_router(accounts_wallet_router, prefix="/api/v1")
app.include_router(biller_catalog_router, prefix="/api/v1")
app.include_router(fees_router, prefix="/api/v1")
app.include_router(fraud_router, prefix="/api/v1")
app.include_router(idempotency_router, prefix="/api/v1")
app.include_router(payment_router, prefix="/api/v1")
app.include_router(topupnet_callbacks_router)


@app.get("/health")
def health_check():
    return {"status": "healthy", "message": "PayLink API is running"}


@app.on_event("startup")
def create_local_tables():
    Base.metadata.create_all(bind=engine)

    from app.modules.payment.service import get_payment_service, set_payment_service
    if get_payment_service() is not None:
        return

    from app.core.events import event_bus
    from app.modules.fees.service import fee_service
    from app.modules.fraud.service import fraud_service
    from app.modules.payment.adapters.biller_factory import build_biller_router_from_env
    from app.modules.payment.adapters.member2_adapters import (
        FeeServiceAdapter,
        FraudServiceAdapter,
    )
    from app.modules.payment.adapters.wallet_adapter import WalletServiceAdapter
    from app.modules.payment.service import PaymentService

    set_payment_service(
        PaymentService(
            fraud_client=FraudServiceAdapter(fraud_service),
            fee_client=FeeServiceAdapter(fee_service),
            wallet_client=WalletServiceAdapter(),
            biller_client=build_biller_router_from_env(),
            event_bus=event_bus,
        )
    )
