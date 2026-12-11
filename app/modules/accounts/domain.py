"""Pure domain logic for wallets and the ledger. No database, no framework."""
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

ZERO = Decimal("0.00")


class EntryType(str, Enum):
    TOPUP = "TOPUP"
    HOLD = "HOLD"
    RELEASE = "RELEASE"
    CHARGE = "CHARGE"
    REFUND = "REFUND"
    FEE_INCOME = "FEE_INCOME"
    COMMISSION = "COMMISSION"


# (effect on available, effect on held) as multipliers of the amount
_EFFECTS: dict[EntryType, tuple[int, int]] = {
    EntryType.TOPUP: (+1, 0),
    EntryType.HOLD: (-1, +1),
    EntryType.RELEASE: (+1, -1),
    EntryType.CHARGE: (0, -1),
    EntryType.REFUND: (+1, 0),
    EntryType.FEE_INCOME: (+1, 0),
    EntryType.COMMISSION: (+1, 0),
}


class InsufficientFunds(Exception):
    pass


@dataclass(frozen=True)
class LedgerEntry:
    entry_type: EntryType
    amount: Decimal

    def __post_init__(self):
        if self.amount <= 0:
            raise ValueError("Ledger amount must be positive")


@dataclass(frozen=True)
class Balance:
    available: Decimal
    held: Decimal


def compute_balance(entries) -> Balance:
        """Balance is never stored: it is the sum of the effects of all entries."""
    available, held = ZERO, ZERO
    for e in entries:
        a, h = _EFFECTS[e.entry_type]
        available += a * e.amount
        held += h * e.amount
    return Balance(available=available, held=held)


def validate_hold(balance: Balance, amount: Decimal) -> None:
    if balance.available < amount:
        raise InsufficientFunds(
            f"Available {balance.available} is less than {amount}"
        )