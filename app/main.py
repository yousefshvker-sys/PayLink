from fastapi import FastAPI

from app.modules.accounts.api import router as accounts_router

app = FastAPI(title="PayLink API")
app.include_router(accounts_router)


@app.get("/")
def home():
    return {"message": "Welcome to PayLink API"}


@app.get("/health")
def health():
    return {"status": "healthy"}
