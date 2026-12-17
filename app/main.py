from fastapi import FastAPI

from app.database import Base, engine
# Register SQLAlchemy models from the modules before creating local tables.
from app.modules.biller_catalog import models as biller_catalog_models  # noqa: F401
from app.modules.fees import models as fees_models  # noqa: F401
from app.modules.fraud import models as fraud_models  # noqa: F401

from app.api.routes import router as accounts_wallet_router
from app.api.topupnet_callbacks import router as topupnet_callbacks_router
from app.modules.biller_catalog.router import router as biller_catalog_router
from app.modules.fees.router import router as fees_router
from app.modules.fraud.router import router as fraud_router
from app.modules.idempotency.router import router as idempotency_router

app = FastAPI(
    title="PayLink",
    description="Bill Payment and Digital Wallet System",
    version="2.0.0",
)

# Member 1: users, wallets, holds, ledger and reconciliation
app.include_router(accounts_wallet_router, prefix="/api/v1")
# Member 2: biller catalog, fees, fraud and idempotency
app.include_router(biller_catalog_router, prefix="/api/v1")
app.include_router(fees_router, prefix="/api/v1")
app.include_router(fraud_router, prefix="/api/v1")
app.include_router(idempotency_router, prefix="/api/v1")
# Members 3 & 4: asynchronous biller callbacks and payment processing integration
app.include_router(topupnet_callbacks_router)

@app.get("/health")
def health_check():
    return {"status": "healthy", "message": "PayLink API is running"}


@app.on_event("startup")
def create_local_tables():
    """Create mapped tables for a fresh local development database."""
    Base.metadata.create_all(bind=engine)
