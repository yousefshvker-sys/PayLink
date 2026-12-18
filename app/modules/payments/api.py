
import os
import secrets
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.modules.payments import service

router = APIRouter(prefix="/payments", tags=["payments"])
SessionDep = Annotated[Session, Depends(get_session)]


class CreatePaymentRequest(BaseModel):
    user_id: str
    service_id: str
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    biller_request: dict


class TopUpNetCallback(BaseModel):
    reference: str
    status: str
    biller_transaction_id: str | None = None


def _payment_view(payment) -> dict:
    return {
        "id": payment.id,
        "reference": payment.reference,
        "user_id": payment.user_id,
        "biller_code": payment.biller_code,
        "amount": f"{Decimal(payment.amount):.2f}",
        "fee": f"{Decimal(payment.fee):.2f}",
        "total": f"{payment.total:.2f}",
        "status": payment.status,
        "failure_reason": payment.failure_reason,
        "created_at": payment.created_at.isoformat(),
    }


@router.post("", status_code=201)
async def create(
    body: CreatePaymentRequest,
    session: SessionDep,
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=1, max_length=255),
    ],
):
    try:
        payment = service.create_payment(
            session=session,
            user_id=body.user_id,
            service_id=body.service_id,
            amount=body.amount,
            biller_request=body.biller_request,
            idempotency_key=idempotency_key,
        )

        if payment.status == "FUNDS_HELD":
            payment = await service.execute_payment(session, payment.id)

        return _payment_view(payment)

    except service.PaymentNotFound:
        raise HTTPException(404, "Payment not found")
    except service.PaymentValidationError as exc:
        raise HTTPException(400, str(exc))
    except service.PaymentError as exc:
        raise HTTPException(400, str(exc))


@router.post("/callbacks/topupnet")
def topupnet_callback(
    body: TopUpNetCallback,
    session: SessionDep,
    callback_secret: Annotated[
        str | None,
        Header(alias="X-TopUpNet-Secret"),
    ] = None,
):
    expected_secret = os.getenv("TOPUPNET_CALLBACK_SECRET")

    if (
        not expected_secret
        or not callback_secret
        or not secrets.compare_digest(callback_secret, expected_secret)
    ):
        raise HTTPException(403, "Invalid callback secret")

    try:
        payment = service.process_topupnet_callback(
            session,
            body.reference,
            body.status,
        )
        return {
            "accepted": True,
            "reference": payment.reference,
            "status": payment.status,
        }
    except service.PaymentNotFound:
        raise HTTPException(404, "Payment reference not found")
    except service.PaymentValidationError as exc:
        raise HTTPException(400, str(exc))


@router.get("/{payment_id}")
def get(
    payment_id: str,
    user_id: str,
    session: SessionDep,
):
    try:
        payment = service.get_payment(
            session,
            payment_id,
            user_id=user_id,
        )
        return _payment_view(payment)
    except service.PaymentNotFound:
        raise HTTPException(404, "Payment not found")
