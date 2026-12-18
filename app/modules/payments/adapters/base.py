
"""Common contract for all external biller adapters."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class BillerStatus(StrEnum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class BillerPaymentRequest:
    reference: str
    account_number: str
    amount: Decimal
    callback_url: str | None = None


@dataclass(frozen=True)
class BillerPaymentResult:
    status: BillerStatus
    reference: str
    biller_transaction_id: str | None = None
    message: str | None = None


class BillerAdapter(Protocol):
    """Interface implemented by every biller integration."""

    async def pay(
        self,
        request: BillerPaymentRequest,
    ) -> BillerPaymentResult:
        """Submit a payment to the external biller."""
        ...

    async def get_status(
        self,
        reference: str,
    ) -> BillerPaymentResult:
        """Query a payment; return UNKNOWN if status cannot be established."""
        ...
