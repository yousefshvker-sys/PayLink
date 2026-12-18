
"""TopUpNet REST/JSON asynchronous biller adapter."""

from urllib.parse import quote

import httpx

from app.modules.payments.adapters.base import (
    BillerAdapter,
    BillerPaymentRequest,
    BillerPaymentResult,
    BillerStatus,
)


class TopUpNetAdapter(BillerAdapter):
    """Communicates with the TopUpNet asynchronous API."""

    def __init__(
        self,
        base_url: str = "http://topupnet:8000",
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client = client

    async def _request(
        self,
        method: str,
        path: str,
        **kwargs,
    ) -> httpx.Response:
        if self.client is not None:
            return await self.client.request(
                method,
                f"{self.base_url}{path}",
                **kwargs,
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return await client.request(
                method,
                f"{self.base_url}{path}",
                **kwargs,
            )

    @staticmethod
    def _parse_status(
        data: dict,
        reference: str,
    ) -> BillerPaymentResult:
        status = data.get("status")
        transaction_id = data.get("biller_transaction_id")

        if status in {"SUCCESS", "success"}:
            return BillerPaymentResult(
                status=BillerStatus.SUCCESS,
                reference=reference,
                biller_transaction_id=transaction_id,
            )

        if status in {"FAILED", "failed"}:
            return BillerPaymentResult(
                status=BillerStatus.FAILED,
                reference=reference,
                biller_transaction_id=transaction_id,
                message="TopUpNet payment failed",
            )

        if status in {"PENDING", "ACCEPTED", "pending", "accepted"}:
            return BillerPaymentResult(
                status=BillerStatus.PENDING,
                reference=reference,
                biller_transaction_id=transaction_id,
            )

        return BillerPaymentResult(
            status=BillerStatus.UNKNOWN,
            reference=reference,
            message="Unrecognized TopUpNet response",
        )

    async def pay(
        self,
        request: BillerPaymentRequest,
    ) -> BillerPaymentResult:
        if not request.callback_url:
            return BillerPaymentResult(
                status=BillerStatus.FAILED,
                reference=request.reference,
                message="TopUpNet callback URL is required",
            )

        payload = {
            "phone_number": request.account_number,
            "amount": str(request.amount),
            "reference": request.reference,
            "callback_url": request.callback_url,
        }

        try:
            response = await self._request(
                "POST",
                "/api/topups",
                json=payload,
            )

            if response.status_code >= 500:
                return BillerPaymentResult(
                    status=BillerStatus.UNKNOWN,
                    reference=request.reference,
                    message="TopUpNet server error",
                )

            response.raise_for_status()
            data = response.json()

            if data.get("status") == "ACCEPTED":
                return BillerPaymentResult(
                    status=BillerStatus.PENDING,
                    reference=request.reference,
                    biller_transaction_id=data.get(
                        "biller_transaction_id"
                    ),
                    message="TopUpNet accepted the top-up request",
                )

            return self._parse_status(data, request.reference)

        except (httpx.TimeoutException, httpx.RequestError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=request.reference,
                message="Could not confirm top-up with TopUpNet",
            )

        except httpx.HTTPStatusError as exc:
            status = (
                BillerStatus.UNKNOWN
                if exc.response.status_code >= 500
                else BillerStatus.FAILED
            )
            return BillerPaymentResult(
                status=status,
                reference=request.reference,
                message="TopUpNet rejected the request",
            )

        except ValueError:
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=request.reference,
                message="Invalid TopUpNet response",
            )

    async def get_status(
        self,
        reference: str,
    ) -> BillerPaymentResult:
        safe_reference = quote(reference, safe="")

        try:
            response = await self._request(
                "GET",
                f"/api/topups/{safe_reference}",
            )

            if response.status_code == 404:
                return BillerPaymentResult(
                    status=BillerStatus.UNKNOWN,
                    reference=reference,
                    message="TopUpNet reference not found",
                )

            if response.status_code >= 500:
                return BillerPaymentResult(
                    status=BillerStatus.UNKNOWN,
                    reference=reference,
                    message="TopUpNet server error",
                )

            response.raise_for_status()
            return self._parse_status(response.json(), reference)

        except (httpx.TimeoutException, httpx.RequestError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Could not retrieve TopUpNet status",
            )

        except (httpx.HTTPStatusError, ValueError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Invalid TopUpNet status response",
            )
