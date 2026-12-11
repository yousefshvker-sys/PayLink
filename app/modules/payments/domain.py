"""Payment life cycle (State pattern). Pure domain: no database, no framework.

The only allowed transitions are the ones of the project brief (section 2.5).
Each state is a class that knows which events it accepts; every other event
raises InvalidTransition.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum


class Status(str, Enum):
    INITIATED = "INITIATED"
    FUNDS_HELD = "FUNDS_HELD"
    SENT_TO_BILLER = "SENT_TO_BILLER"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    REJECTED = "REJECTED"
    REFUNDED = "REFUNDED"


class InvalidTransition(Exception):
    pass


@dataclass(frozen=True)
class Transition:
    from_status: Status
    to_status: Status
    event: str
    reason: str | None
    at: datetime


class _State:
    """Default behaviour: every event is refused. Concrete states override."""

    status: Status
    final = False

    def _deny(self, event: str):
        raise InvalidTransition(f"'{event}' is not allowed in state {self.status.value}")

    def hold_funds(self, p: "Payment", reason):
        self._deny("hold_funds")

    def reject(self, p: "Payment", reason):
        self._deny("reject")

    def send_to_biller(self, p: "Payment", reason):
        self._deny("send_to_biller")

    def confirm(self, p: "Payment", reason):
        self._deny("confirm")

    def refuse(self, p: "Payment", reason):
        self._deny("refuse")

    def time_out(self, p: "Payment", reason):
        self._deny("time_out")

    def release_hold(self, p: "Payment", reason):
        self._deny("release_hold")


class _Initiated(_State):
    status = Status.INITIATED

    def hold_funds(self, p, reason):
        p._move(Status.FUNDS_HELD, "hold_funds", reason)

    def reject(self, p, reason):
        p._move(Status.REJECTED, "reject", reason)


class _FundsHeld(_State):
    status = Status.FUNDS_HELD

    def send_to_biller(self, p, reason):
        p._move(Status.SENT_TO_BILLER, "send_to_biller", reason)


class _SentToBiller(_State):
    status = Status.SENT_TO_BILLER

    def confirm(self, p, reason):
        p._move(Status.COMPLETED, "confirm", reason)

    def refuse(self, p, reason):
        p._move(Status.FAILED, "refuse", reason)

    def time_out(self, p, reason):
        p._move(Status.UNKNOWN, "time_out", reason)


class _Unknown(_State):
    """Never refunded directly: it must first become Failed (or Completed)."""

    status = Status.UNKNOWN

    def confirm(self, p, reason):
        p._move(Status.COMPLETED, "confirm", reason)

    def refuse(self, p, reason):
        p._move(Status.FAILED, "refuse", reason)


class _Failed(_State):
    status = Status.FAILED

    def release_hold(self, p, reason):
        p._move(Status.REFUNDED, "release_hold", reason)


class _Completed(_State):
    status = Status.COMPLETED
    final = True


class _Rejected(_State):
    status = Status.REJECTED
    final = True


class _Refunded(_State):
    status = Status.REFUNDED
    final = True


_STATES: dict[Status, _State] = {
    s.status: s
    for s in (
        _Initiated(),
        _FundsHeld(),
        _SentToBiller(),
        _Unknown(),
        _Failed(),
        _Completed(),
        _Rejected(),
        _Refunded(),
    )
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Payment:
    def __init__(
        self,
        amount: Decimal,
        fee: Decimal,
        biller_code: str,
        status: Status = Status.INITIATED,
        clock: Callable[[], datetime] = _utc_now,
    ):
        self.amount = amount
        self.fee = fee
        self.biller_code = biller_code
        self._state = _STATES[status]
        self._clock = clock
        self.history: list[Transition] = []

    @property
    def status(self) -> Status:
        return self._state.status

    @property
    def total(self) -> Decimal:
        return self.amount + self.fee

    @property
    def is_final(self) -> bool:
        return self._state.final

    # --- events (each one is delegated to the current state) -------------
    def hold_funds(self, reason: str | None = None) -> None:
        self._state.hold_funds(self, reason)

    def reject(self, reason: str | None = None) -> None:
        self._require_reason(reason)
        self._state.reject(self, reason)

    def send_to_biller(self, reason: str | None = None) -> None:
        self._state.send_to_biller(self, reason)

    def confirm(self, reason: str | None = None) -> None:
        self._state.confirm(self, reason)

    def refuse(self, reason: str | None = None) -> None:
        self._require_reason(reason)
        self._state.refuse(self, reason)

    def time_out(self, reason: str | None = None) -> None:
        self._state.time_out(self, reason)

    def release_hold(self, reason: str | None = None) -> None:
        self._state.release_hold(self, reason)

    # --- internals ---------------------------------------------------------
    @staticmethod
    def _require_reason(reason: str | None) -> None:
        if not reason or not reason.strip():
            raise ValueError("A reason is required (it is shown to the customer)")

    def _move(self, new_status: Status, event: str, reason: str | None) -> None:
        self.history.append(
            Transition(self.status, new_status, event, reason, self._clock())
        )
        self._state = _STATES[new_status]
