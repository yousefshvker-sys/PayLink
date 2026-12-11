from datetime import UTC, datetime
from decimal import Decimal
from itertools import product

import pytest

from app.modules.payments.domain import InvalidTransition, Payment, Status

D = Decimal
S = Status

EVENTS = [
    "hold_funds",
    "reject",
    "send_to_biller",
    "confirm",
    "refuse",
    "time_out",
    "release_hold",
]

# The life cycle table of the project brief (section 2.5), written
# independently of the implementation: (current state, event) -> next state.
ALLOWED = {
    (S.INITIATED, "hold_funds"): S.FUNDS_HELD,
    (S.INITIATED, "reject"): S.REJECTED,
    (S.FUNDS_HELD, "send_to_biller"): S.SENT_TO_BILLER,
    (S.SENT_TO_BILLER, "confirm"): S.COMPLETED,
    (S.SENT_TO_BILLER, "refuse"): S.FAILED,
    (S.SENT_TO_BILLER, "time_out"): S.UNKNOWN,
    (S.UNKNOWN, "confirm"): S.COMPLETED,
    (S.UNKNOWN, "refuse"): S.FAILED,
    (S.FAILED, "release_hold"): S.REFUNDED,
}


def new_payment(status: Status = S.INITIATED, **kwargs) -> Payment:
    return Payment(
        amount=D("350.00"),
        fee=D("2.50"),
        biller_code="ELECTROCO",
        status=status,
        **kwargs,
    )


def test_new_payment_starts_as_initiated():
    assert new_payment().status == S.INITIATED


def test_total_is_amount_plus_fee():
    assert new_payment().total == D("352.50")


def test_happy_path_completes_and_records_every_step():
    p = new_payment()
    p.hold_funds()
    p.send_to_biller()
    p.confirm()
    assert p.status == S.COMPLETED
    assert [(t.from_status, t.to_status, t.event) for t in p.history] == [
        (S.INITIATED, S.FUNDS_HELD, "hold_funds"),
        (S.FUNDS_HELD, S.SENT_TO_BILLER, "send_to_biller"),
        (S.SENT_TO_BILLER, S.COMPLETED, "confirm"),
    ]


def test_fraud_or_funds_failure_rejects_the_payment():
    p = new_payment()
    p.reject("Daily limit exceeded")
    assert p.status == S.REJECTED
    assert p.history[-1].reason == "Daily limit exceeded"


def test_biller_refusal_fails_then_releasing_the_hold_refunds():
    p = new_payment(S.SENT_TO_BILLER)
    p.refuse("AquaCo error 1003")
    assert p.status == S.FAILED
    p.release_hold()
    assert p.status == S.REFUNDED


def test_timeout_makes_the_payment_unknown_and_late_confirmation_completes_it():
    p = new_payment(S.SENT_TO_BILLER)
    p.time_out()
    assert p.status == S.UNKNOWN
    p.confirm("Confirmed by retry")
    assert p.status == S.COMPLETED


def test_unknown_payment_can_fail_later_and_only_then_be_refunded():
    p = new_payment(S.SENT_TO_BILLER)
    p.time_out()
    p.refuse("Reconciliation found no payment")
    assert p.status == S.FAILED
    p.release_hold()
    assert p.status == S.REFUNDED


def test_unknown_payment_is_never_refunded_directly():
    p = new_payment(S.UNKNOWN)
    with pytest.raises(InvalidTransition):
        p.release_hold()
    assert p.status == S.UNKNOWN


@pytest.mark.parametrize("event", ["reject", "refuse"])
def test_rejecting_or_refusing_requires_a_reason(event):
    state = S.INITIATED if event == "reject" else S.SENT_TO_BILLER
    p = new_payment(state)
    with pytest.raises(ValueError):
        getattr(p, event)("")
    with pytest.raises(ValueError):
        getattr(p, event)(None)
    assert p.status == state
    assert p.history == []


@pytest.mark.parametrize(
    ("state", "event"),
    list(product(S, EVENTS)),
    ids=[f"{s.value}-{e}" for s, e in product(S, EVENTS)],
)
def test_every_state_event_pair_follows_the_lifecycle_table(state, event):
    p = new_payment(state)
    if (state, event) in ALLOWED:
        getattr(p, event)("because")
        assert p.status == ALLOWED[(state, event)]
        assert len(p.history) == 1
    else:
        with pytest.raises(InvalidTransition):
            getattr(p, event)("because")
        assert p.status == state  # nothing changed
        assert p.history == []  # nothing recorded


@pytest.mark.parametrize("state", [S.COMPLETED, S.REJECTED, S.REFUNDED])
def test_completed_rejected_and_refunded_are_final(state):
    assert new_payment(state).is_final


@pytest.mark.parametrize(
    "state",
    [S.INITIATED, S.FUNDS_HELD, S.SENT_TO_BILLER, S.UNKNOWN, S.FAILED],
)
def test_other_states_are_not_final(state):
    assert not new_payment(state).is_final


def test_history_records_reason_and_time_from_the_clock():
    moment = datetime(2026, 12, 11, 10, 30, tzinfo=UTC)
    p = new_payment(clock=lambda: moment)
    p.reject("Account blocked")
    entry = p.history[0]
    assert entry.at == moment
    assert entry.reason == "Account blocked"
