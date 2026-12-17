from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine
from app.modules.biller_catalog import models as biller_models
from app.modules.biller_catalog.router import router as biller_catalog_router
from app.modules.fees import models as fee_models
from app.modules.fees.router import router as fees_router
from app.modules.fraud import models as fraud_models
from app.modules.fraud.router import router as fraud_router
from app.modules.idempotency import models as idempotency_models
from app.modules.idempotency.router import router as idempotency_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="PayLink",
    description="Bill Payment and Digital Wallet System",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(biller_catalog_router)
app.include_router(fees_router)
app.include_router(fraud_router)
app.include_router(idempotency_router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "PayLink API is running",
    }
