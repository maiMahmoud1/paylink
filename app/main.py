from fastapi import FastAPI
from app.api.routes import router

app = FastAPI(title="PayLink - Accounts, Wallet & Reconciliation", version="1.0.0")
app.include_router(router, prefix="/api/v1")

@app.get("/health")
def health():
    return {"status": "ok"}
