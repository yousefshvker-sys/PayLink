from decimal import Decimal

import pytest

from app.modules.accounts.domain import (
    EntryType,
    InsufficientFunds,
    LedgerEntry,
    compute_balance,
    validate_hold,
)


def entry(entry_type: EntryType, amount: str) -> LedgerEntry:
    return LedgerEntry(entry_type=entry_type, amount=Decimal(amount))


def test_empty_ledger_gives_zero_balance():
    balance = compute_balance([])
    assert balance.available == Decimal("0.00")
    assert balance.held == Decimal("0.00")


def test_topup_increases_available():
    balance = compute_balance([entry(EntryType.TOPUP, "500.00")])
    assert balance.available == Decimal("500.00")
    assert balance.held == Decimal("0.00")


def test_hold_moves_money_from_available_to_held():
    balance = compute_balance(
        [entry(EntryType.TOPUP, "500.00"), entry(EntryType.HOLD, "352.50")]
    )
    assert balance.available == Decimal("147.50")
    assert balance.held == Decimal("352.50")


def test_release_returns_held_money_to_available():
    balance = compute_balance(
        [
            entry(EntryType.TOPUP, "500.00"),
            entry(EntryType.HOLD, "352.50"),
            entry(EntryType.RELEASE, "352.50"),
        ]
    )
    assert balance.available == Decimal("500.00")
    assert balance.held == Decimal("0.00")


def test_charge_spends_held_money():
    balance = compute_balance(
        [
            entry(EntryType.TOPUP, "500.00"),
            entry(EntryType.HOLD, "352.50"),
            entry(EntryType.CHARGE, "352.50"),
        ]
    )
    assert balance.available == Decimal("147.50")
    assert balance.held == Decimal("0.00")


def test_balance_uses_exact_decimals_not_floats():
    balance = compute_balance(
        [entry(EntryType.TOPUP, "0.10"), entry(EntryType.TOPUP, "0.20")]
    )
    assert balance.available == Decimal("0.30")


def test_hold_is_rejected_when_funds_are_insufficient():
    balance = compute_balance([entry(EntryType.TOPUP, "100.00")])
    with pytest.raises(InsufficientFunds):
        validate_hold(balance, Decimal("100.01"))


def test_hold_of_exact_available_amount_is_allowed():
    balance = compute_balance([entry(EntryType.TOPUP, "100.00")])
    validate_hold(balance, Decimal("100.00"))  # no exception


def test_amount_must_be_positive():
    with pytest.raises(ValueError):
        entry(EntryType.TOPUP, "0.00")
    with pytest.raises(ValueError):
        entry(EntryType.TOPUP, "-5.00")