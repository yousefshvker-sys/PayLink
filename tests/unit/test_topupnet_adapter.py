
import json
from decimal import Decimal

import httpx
import pytest

from app.modules.payments.adapters.base import (
    BillerPaymentRequest,
    BillerStatus,
)
from app.modules.payments.adapters.topupnet import TopUpNetAdapter


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def payment_request():
    return BillerPaymentRequest(
        reference="TU-123",
        account_number="01012345678",
        amount=Decimal("100.00"),
        callback_url="http://paylink:8000/api/callbacks/topupnet",
    )


@pytest.mark.anyio
async def test_pay_accepted(payment_request):
    async def handler(request):
        payload = json.loads(request.content)

        assert request.url.path == "/api/topups"
        assert payload["phone_number"] == "01012345678"
        assert payload["amount"] == "100.00"
        assert payload["reference"] == "TU-123"
        assert payload["callback_url"] == payment_request.callback_url

        return httpx.Response(
            202,
            json={"reference": "TU-123", "status": "ACCEPTED"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.PENDING
    assert result.reference == "TU-123"


@pytest.mark.anyio
async def test_pay_without_callback_url(payment_request):
    request = BillerPaymentRequest(
        reference=payment_request.reference,
        account_number=payment_request.account_number,
        amount=payment_request.amount,
    )

    async with httpx.AsyncClient() as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.pay(request)

    assert result.status == BillerStatus.FAILED
    assert result.message == "TopUpNet callback URL is required"


@pytest.mark.anyio
async def test_pay_server_error(payment_request):
    async def handler(request):
        return httpx.Response(500)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.UNKNOWN


@pytest.mark.anyio
async def test_pay_timeout(payment_request):
    async def handler(request):
        raise httpx.TimeoutException("Request timed out")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.UNKNOWN


@pytest.mark.anyio
async def test_get_status_success():
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "reference": "TU-123",
                "status": "SUCCESS",
                "biller_transaction_id": "TU98765",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.get_status("TU-123")

    assert result.status == BillerStatus.SUCCESS
    assert result.biller_transaction_id == "TU98765"


@pytest.mark.anyio
async def test_get_status_failed():
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "reference": "TU-123",
                "status": "FAILED",
                "biller_transaction_id": "TU98765",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.get_status("TU-123")

    assert result.status == BillerStatus.FAILED


@pytest.mark.anyio
async def test_get_status_pending():
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "reference": "TU-123",
                "status": "PENDING",
                "biller_transaction_id": "TU98765",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.get_status("TU-123")

    assert result.status == BillerStatus.PENDING


@pytest.mark.anyio
async def test_get_status_not_found():
    async def handler(request):
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = TopUpNetAdapter(client=client)
        result = await adapter.get_status("TU-123")

    assert result.status == BillerStatus.UNKNOWN
