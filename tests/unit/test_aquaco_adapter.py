
import httpx
import pytest

from app.modules.payments.adapters.aquaco import AquaCoAdapter
from app.modules.payments.adapters.base import (
    BillerPaymentRequest,
    BillerStatus,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def payment_request():
    return BillerPaymentRequest(
        reference="AQ-123",
        account_number="12345678",
        amount=100.00,
    )


@pytest.mark.anyio
async def test_pay_success(payment_request):
    async def handler(request):
        assert request.url.path == "/soap/payment"
        assert b"<AccountNumber>12345678</AccountNumber>" in request.content
        assert b"<Reference>AQ-123</Reference>" in request.content

        return httpx.Response(
            200,
            text=(
                "<PaymentResponse>"
                "<ResultCode>0</ResultCode>"
                "<Message>OK</Message>"
                "<TransactionId>AQ-12345</TransactionId>"
                "</PaymentResponse>"
            ),
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = AquaCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.SUCCESS
    assert result.reference == "AQ-123"
    assert result.biller_transaction_id == "AQ-12345"


@pytest.mark.anyio
async def test_pay_account_not_found(payment_request):
    async def handler(request):
        return httpx.Response(
            200,
            text=(
                "<PaymentResponse>"
                "<ResultCode>1001</ResultCode>"
                "<Message>ACCOUNT_NOT_FOUND</Message>"
                "</PaymentResponse>"
            ),
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = AquaCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.FAILED
    assert result.message == "ACCOUNT_NOT_FOUND"


@pytest.mark.anyio
async def test_pay_amount_exceeds_bill(payment_request):
    async def handler(request):
        return httpx.Response(
            200,
            text=(
                "<PaymentResponse>"
                "<ResultCode>1002</ResultCode>"
                "<Message>AMOUNT_EXCEEDS_BILL</Message>"
                "</PaymentResponse>"
            ),
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = AquaCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.FAILED


@pytest.mark.anyio
async def test_pay_server_error(payment_request):
    async def handler(request):
        return httpx.Response(500)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = AquaCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.UNKNOWN


@pytest.mark.anyio
async def test_pay_timeout(payment_request):
    async def handler(request):
        raise httpx.TimeoutException("Request timed out")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        adapter = AquaCoAdapter(client=client)
        result = await adapter.pay(payment_request)

    assert result.status == BillerStatus.UNKNOWN


@pytest.mark.anyio
async def test_get_status_returns_unknown():
    async with httpx.AsyncClient() as client:
        adapter = AquaCoAdapter(client=client)
        result = await adapter.get_status("AQ-123")

    assert result.status == BillerStatus.UNKNOWN
    assert result.reference == "AQ-123"
