"""AquaCo mock: water, SOAP-style XML over HTTP, slow (2 to 4 seconds)."""
import random
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from xml.sax.saxutils import escape

from fastapi import FastAPI, Request, Response

from mock_billers.common import MockState, admin_router, pause

app = FastAPI(title="AquaCo mock")
state = MockState()
app.include_router(admin_router(state, {"ok", "slow", "refuse", "error"}))

DEFAULT_DELAY = (2.0, 4.0)
UNKNOWN_ACCOUNT = "00000000"
BILL_AMOUNT = Decimal("120.00")


def _xml(body: str, status: int = 200) -> Response:
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?>{body}',
        media_type="application/xml",
        status_code=status,
    )


def _result(tag: str, code: int, message: str, extra: str = "", status: int = 200):
    return _xml(
        f"<{tag}><ResultCode>{code}</ResultCode>"
        f"<Message>{escape(message)}</Message>{extra}</{tag}>",
        status,
    )


def _text(root: ET.Element, tag: str) -> str | None:
    element = root.find(f".//{tag}")
    return element.text.strip() if element is not None and element.text else None


def _parse(raw: bytes) -> ET.Element | None:
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        return None


async def _delay():
    await pause(state.delay_seconds or random.uniform(*DEFAULT_DELAY))


@app.post("/soap/inquiry")
async def inquiry(request: Request):
    root = _parse(await request.body())
    if root is None:
        return _result("BillInquiryResponse", 1000, "INVALID_REQUEST", status=400)
    if state.mode == "error":
        return _result("BillInquiryResponse", 9999, "INTERNAL_ERROR", status=500)
    await _delay()
    account = _text(root, "AccountNumber") or ""
    if account == UNKNOWN_ACCOUNT:
        return _result("BillInquiryResponse", 1001, "ACCOUNT_NOT_FOUND")
    return _result(
        "BillInquiryResponse",
        0,
        "OK",
        f"<AccountNumber>{escape(account)}</AccountNumber>"
        f"<AmountDue>{BILL_AMOUNT}</AmountDue>",
    )


@app.post("/soap/payment")
async def pay(request: Request):
    root = _parse(await request.body())
    if root is None:
        return _result("PaymentResponse", 1000, "INVALID_REQUEST", status=400)
    if state.mode == "error":
        return _result("PaymentResponse", 9999, "INTERNAL_ERROR", status=500)
    await _delay()

    account = _text(root, "AccountNumber") or ""
    reference = _text(root, "Reference") or ""
    try:
        amount = Decimal(_text(root, "Amount") or "")
    except InvalidOperation:
        return _result("PaymentResponse", 1000, "INVALID_REQUEST", status=400)

    existing = state.payments.get(reference)
    if existing is None:
        if account == UNKNOWN_ACCOUNT:
            return _result("PaymentResponse", 1001, "ACCOUNT_NOT_FOUND")
        if amount > BILL_AMOUNT:
            return _result("PaymentResponse", 1002, "AMOUNT_EXCEEDS_BILL")
        if state.mode == "refuse":
            return _result("PaymentResponse", 1003, "PAYMENT_DECLINED")
        existing = {
            "reference": reference,
            "account_number": account,
            "amount": f"{amount:.2f}",
            "status": "PAID",
            "biller_transaction_id": state.next_id("AQ"),
        }
        state.payments[reference] = existing
    return _result(
        "PaymentResponse",
        0,
        "OK",
        f"<TransactionId>{existing['biller_transaction_id']}</TransactionId>",
    )
