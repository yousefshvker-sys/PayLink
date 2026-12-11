"""ElectroCo mock: electricity, REST + JSON, fast, payment confirmed immediately."""
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from mock_billers.common import MockState, admin_router, pause

app = FastAPI(title="ElectroCo mock")
state = MockState()
app.include_router(admin_router(state, {"ok", "slow", "refuse", "error"}))

UNKNOWN_METER = "00000000"
BILL_AMOUNT = "350.00"


class PaymentIn(BaseModel):
    meter_number: str
    amount: Decimal = Field(gt=0)
    reference: str


def _fail_if_error_mode():
    if state.mode == "error":
        raise HTTPException(500, {"error_code": "E5000", "message": "Internal error"})


@app.get("/api/v1/bills/{meter_number}")
async def inquiry(meter_number: str):
    _fail_if_error_mode()
    if state.mode == "slow":
        await pause(state.delay_seconds)
    if meter_number == UNKNOWN_METER:
        raise HTTPException(
            404, {"error_code": "METER_NOT_FOUND", "message": "Unknown meter"}
        )
    return {
        "meter_number": meter_number,
        "customer_name": "Test Customer",
        "amount_due": BILL_AMOUNT,
        "currency": "EGP",
    }


@app.post("/api/v1/payments")
async def pay(body: PaymentIn):
    _fail_if_error_mode()
    existing = state.payments.get(body.reference)
    if existing is None:
        if state.mode == "refuse":
            return {
                "reference": body.reference,
                "status": "REFUSED",
                "error_code": "E1001",
                "message": "Payment refused by ElectroCo",
            }
        existing = {
            "reference": body.reference,
            "meter_number": body.meter_number,
            "amount": f"{body.amount:.2f}",
            "status": "PAID",
            "biller_transaction_id": state.next_id("EC"),
        }
        state.payments[body.reference] = existing
    # The payment is recorded BEFORE a slow answer: ElectroCo received it
    # even if PayLink gave up waiting (the "Unknown" case).
    if state.mode == "slow":
        await pause(state.delay_seconds)
    return existing


@app.get("/api/v1/payments/{reference}")
async def payment_status(reference: str):
    _fail_if_error_mode()
    found = state.payments.get(reference)
    if found is None:
        raise HTTPException(
            404, {"error_code": "PAYMENT_NOT_FOUND", "message": "Not received"}
        )
    return found
