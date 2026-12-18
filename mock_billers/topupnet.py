
"""TopUpNet mock: mobile top-up, REST + JSON, asynchronous.

Replies "accepted" first, then calls the callback URL with "success" or "failed".
"""

import asyncio
import logging
import os
from decimal import Decimal

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from mock_billers.common import MockState, admin_router

log = logging.getLogger("topupnet")
app = FastAPI(title="TopUpNet mock")
state = MockState()

app.include_router(
    admin_router(state, {"ok", "fail", "duplicate_callback", "no_callback", "error"})
)


class TopUpIn(BaseModel):
    phone_number: str = Field(pattern=r"^01[0125]\d{8}$")
    amount: Decimal = Field(gt=0)
    reference: str
    callback_url: str


async def deliver(url: str, payload: dict) -> None:
    secret = os.getenv("TOPUPNET_CALLBACK_SECRET")

    if not secret:
        log.error("TOPUPNET_CALLBACK_SECRET is not configured")
        return

    headers = {"X-TopUpNet-Secret": secret}

    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                url,
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("callback to %s failed: %s", url, exc)


async def _complete(reference: str, callback_url: str, mode: str, delay: float):
    if mode == "no_callback":
        return

    await asyncio.sleep(delay)

    record = state.payments[reference]
    success = mode != "fail"

    record["status"] = "SUCCESS" if success else "FAILED"

    payload = {
        "reference": reference,
        "status": "success" if success else "failed",
        "biller_transaction_id": record["biller_transaction_id"],
    }

    await deliver(callback_url, payload)

    if mode == "duplicate_callback":
        await deliver(callback_url, payload)


@app.post("/api/topups", status_code=202)
async def accept(body: TopUpIn, background: BackgroundTasks):
    if state.mode == "error":
        raise HTTPException(
            500,
            {"error_code": "T5000", "message": "Internal error"},
        )

    if body.reference not in state.payments:
        state.payments[body.reference] = {
            "reference": body.reference,
            "phone_number": body.phone_number,
            "amount": f"{body.amount:.2f}",
            "status": "PENDING",
            "biller_transaction_id": state.next_id("TU"),
        }

        background.add_task(
            _complete,
            body.reference,
            body.callback_url,
            state.mode,
            state.callback_delay_seconds,
        )

    return {"reference": body.reference, "status": "ACCEPTED"}


@app.get("/api/topups/{reference}")
async def status(reference: str):
    found = state.payments.get(reference)

    if found is None:
        raise HTTPException(404, {"error_code": "NOT_FOUND"})

    return found
