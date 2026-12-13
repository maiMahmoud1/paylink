from fastapi import FastAPI

from app.modules.biller_catalog.router import router as biller_catalog_router
from app.modules.fees.router import router as fees_router
from app.modules.fraud.router import router as fraud_router
from app.modules.idempotency.router import router as idempotency_router

app = FastAPI(
    title="PayLink",
    description="Bill Payment and Digital Wallet System",
    version="1.0.0"
)

app.include_router(biller_catalog_router)
app.include_router(fees_router)
app.include_router(fraud_router)
app.include_router(idempotency_router)

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "PayLink API is running"
    }
