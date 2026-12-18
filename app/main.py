from fastapi import FastAPI

from app.modules.accounts.api import router as accounts_router
from app.modules.catalog.api import admin_router, public_router
from app.modules.payments.api import router as payments_router

app = FastAPI(title="PayLink API")

app.include_router(accounts_router)
app.include_router(public_router)
app.include_router(admin_router)
app.include_router(payments_router)


@app.get("/")
def home():
    return {"message": "Welcome to PayLink API"}


@app.get("/health")
def health():
    return {"status": "healthy"}
