
"""AquaCo SOAP/XML biller adapter."""

import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import httpx

from app.modules.payments.adapters.base import (
    BillerAdapter,
    BillerPaymentRequest,
    BillerPaymentResult,
    BillerStatus,
)


class AquaCoAdapter(BillerAdapter):
    """Communicates with the AquaCo SOAP-style API."""

    def __init__(
        self,
        base_url: str = "http://aquaco:8000",
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client = client

    async def _request(self, path: str, content: str) -> httpx.Response:
        headers = {"Content-Type": "application/xml"}

        if self.client is not None:
            return await self.client.post(
                f"{self.base_url}{path}",
                content=content,
                headers=headers,
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return await client.post(
                f"{self.base_url}{path}",
                content=content,
                headers=headers,
            )

    @staticmethod
    def _parse_result(
        response: httpx.Response,
        reference: str,
    ) -> BillerPaymentResult:
        if response.status_code >= 500:
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="AquaCo server error",
            )

        try:
            root = ET.fromstring(response.content)
        except ET.ParseError:
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Invalid AquaCo XML response",
            )

        code_element = root.find(".//ResultCode")

        if code_element is None or code_element.text is None:
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Missing AquaCo result code",
            )

        code = code_element.text.strip()
        message_element = root.find(".//Message")
        message = (
            message_element.text.strip()
            if message_element is not None and message_element.text
            else "AquaCo response"
        )

        if code == "0":
            transaction_element = root.find(".//TransactionId")
            transaction_id = (
                transaction_element.text.strip()
                if transaction_element is not None
                and transaction_element.text
                else None
            )

            return BillerPaymentResult(
                status=BillerStatus.SUCCESS,
                reference=reference,
                biller_transaction_id=transaction_id,
                message=message,
            )

        if code in {"1000", "1001", "1002", "1003"}:
            return BillerPaymentResult(
                status=BillerStatus.FAILED,
                reference=reference,
                message=message,
            )

        return BillerPaymentResult(
            status=BillerStatus.UNKNOWN,
            reference=reference,
            message=message,
        )

    async def pay(
        self,
        request: BillerPaymentRequest,
    ) -> BillerPaymentResult:
        xml_body = (
            "<PaymentRequest>"
            f"<AccountNumber>{escape(request.account_number)}</AccountNumber>"
            f"<Reference>{escape(request.reference)}</Reference>"
            f"<Amount>{request.amount:.2f}</Amount>"
            "</PaymentRequest>"
        )

        try:
            response = await self._request(
                "/soap/payment",
                xml_body,
            )
            return self._parse_result(response, request.reference)

        except (httpx.TimeoutException, httpx.RequestError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=request.reference,
                message="Could not confirm payment with AquaCo",
            )

    async def get_status(
        self,
        reference: str,
    ) -> BillerPaymentResult:
        return BillerPaymentResult(
            status=BillerStatus.UNKNOWN,
            reference=reference,
            message="AquaCo does not provide a payment status endpoint",
        )
