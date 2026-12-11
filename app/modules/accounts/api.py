from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.modules.accounts import service

router = APIRouter(tags=["accounts"])
SessionDep = Annotated[Session, Depends(get_session)]


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^01[0125]\d{8}$")


class TopUpRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    source: Literal["CARD", "AGENT_CASH"]


def _wallet_view(session: Session, wallet_id: str) -> dict:
    b = service.get_balance(session, wallet_id)
    return {
        "id": wallet_id,
        "available": f"{b.available:.2f}",
        "held": f"{b.held:.2f}",
    }


@router.post("/customers", status_code=201)
def register(body: RegisterRequest, session: SessionDep):
    try:
        user = service.register_customer(session, body.full_name, body.phone)
    except service.PhoneAlreadyRegistered:
        raise HTTPException(409, "Phone number is already registered")
    return {
        "id": user.id,
        "full_name": user.full_name,
        "phone": user.phone,
        "verification_level": user.verification_level,
        "wallet": _wallet_view(session, user.wallet.id),
    }


@router.get("/wallets/{wallet_id}")
def get_wallet(wallet_id: str, session: SessionDep):
    try:
        return _wallet_view(session, wallet_id)
    except service.WalletNotFound:
        raise HTTPException(404, "Wallet not found")


@router.post("/wallets/{wallet_id}/topups", status_code=201)
def top_up(wallet_id: str, body: TopUpRequest, session: SessionDep):
    try:
        entry = service.top_up(session, wallet_id, body.amount, body.source)
    except service.WalletNotFound:
        raise HTTPException(404, "Wallet not found")
    return {"entry_id": entry.id, "amount": f"{Decimal(entry.amount):.2f}"}


@router.get("/wallets/{wallet_id}/transactions")
def transactions(wallet_id: str, session: SessionDep):
    try:
        rows = service.list_transactions(session, wallet_id)
    except service.WalletNotFound:
        raise HTTPException(404, "Wallet not found")
    return [
        {
            "id": r.id,
            "entry_type": r.entry_type,
            "amount": f"{Decimal(r.amount):.2f}",
            "reference": r.reference,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
