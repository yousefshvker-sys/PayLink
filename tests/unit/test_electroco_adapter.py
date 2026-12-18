
import httpx
import pytest

from app.modules.payments.adapters.base import (
    BillerPaymentRequest,
    BillerStatus,
)
from app.modules.payments.adapters.electroco import ElectroCoAdapter


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def payment_request():
    return BillerPaymentRequest(
        reference="PAY-123",
        account_number="12345678",
        amount=100.00,
    )


@pytest.mark.anyio
async def test_pay_success(payment_request):
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "reference": "PAY-123",
                "status": "PAID",
                "biller_transaction_id": "EC-123",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = ElectroCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.SUCCESS
    assert result.reference == "PAY-123"
    assert result.biller_transaction_id == "EC-123"


@pytest.mark.anyio
async def test_pay_refused(payment_request):
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "reference": "PAY-123",
                "status": "REFUSED",
                "message": "Payment refused",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = ElectroCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.FAILED
    assert result.message == "Payment refused"


@pytest.mark.anyio
async def test_pay_server_error(payment_request):
    async def handler(request):
        return httpx.Response(500)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = ElectroCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.UNKNOWN


@pytest.mark.anyio
async def test_pay_timeout(payment_request):
    async def handler(request):
        raise httpx.TimeoutException("Request timed out")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = ElectroCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.UNKNOWN


@pytest.mark.anyio
async def test_get_status_success():
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "reference": "PAY-123",
                "status": "PAID",
                "biller_transaction_id": "EC-123",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = ElectroCoAdapter(client=client)
        result = await adapter.get_status("PAY-123")

    assert result.status == BillerStatus.SUCCESS
    assert result.biller_transaction_id == "EC-123"


@pytest.mark.anyio
async def test_get_status_not_found():
    async def handler(request):
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = ElectroCoAdapter(client=client)
        result = await adapter.get_status("PAY-123")

    assert result.status == BillerStatus.UNKNOWN
