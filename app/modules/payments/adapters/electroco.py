
"""ElectroCo REST/JSON biller adapter."""

import httpx

from app.modules.payments.adapters.base import (
    BillerAdapter,
    BillerPaymentRequest,
    BillerPaymentResult,
    BillerStatus,
)


class ElectroCoAdapter(BillerAdapter):
    """Communicates with the ElectroCo mock or real API."""

    def __init__(
        self,
        base_url: str = "http://electroco:8000",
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

    async def pay(
        self,
        request: BillerPaymentRequest,
    ) -> BillerPaymentResult:
        payload = {
            "meter_number": request.account_number,
            "amount": str(request.amount),
            "reference": request.reference,
        }

        try:
            response = await self._request(
                "POST",
                "/api/v1/payments",
                json=payload,
            )

            if response.status_code >= 500:
                return BillerPaymentResult(
                    status=BillerStatus.UNKNOWN,
                    reference=request.reference,
                    message="ElectroCo server error",
                )

            response.raise_for_status()
            data = response.json()

            if data.get("status") == "PAID":
                return BillerPaymentResult(
                    status=BillerStatus.SUCCESS,
                    reference=request.reference,
                    biller_transaction_id=data.get(
                        "biller_transaction_id"
                    ),
                )

            if data.get("status") == "REFUSED":
                return BillerPaymentResult(
                    status=BillerStatus.FAILED,
                    reference=request.reference,
                    message=data.get("message", "Payment refused"),
                )

            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=request.reference,
                message="Unrecognized ElectroCo response",
            )

        except (httpx.TimeoutException, httpx.RequestError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=request.reference,
                message="Could not confirm payment with ElectroCo",
            )

        except (httpx.HTTPStatusError, ValueError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=request.reference,
                message="Invalid response from ElectroCo",
            )

    async def get_status(
        self,
        reference: str,
    ) -> BillerPaymentResult:
        try:
            response = await self._request(
                "GET",
                f"/api/v1/payments/{reference}",
            )

            if response.status_code == 404:
                return BillerPaymentResult(
                    status=BillerStatus.UNKNOWN,
                    reference=reference,
                    message="Payment reference not found",
                )

            response.raise_for_status()
            data = response.json()

            if data.get("status") == "PAID":
                return BillerPaymentResult(
                    status=BillerStatus.SUCCESS,
                    reference=reference,
                    biller_transaction_id=data.get(
                        "biller_transaction_id"
                    ),
                )

            if data.get("status") == "REFUSED":
                return BillerPaymentResult(
                    status=BillerStatus.FAILED,
                    reference=reference,
                    message=data.get("message", "Payment refused"),
                )

            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Unrecognized ElectroCo status",
            )

        except (httpx.TimeoutException, httpx.RequestError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Could not retrieve payment status",
            )

        except (httpx.HTTPStatusError, ValueError):
            return BillerPaymentResult(
                status=BillerStatus.UNKNOWN,
                reference=reference,
                message="Invalid response from ElectroCo",
            )
