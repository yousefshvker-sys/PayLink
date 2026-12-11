"""Fraud checks as a Chain of Responsibility. Pure domain: no database.

Each rule looks at one thing. A rule either rejects the payment (and the chain
stops) or passes it to the next rule. The caller gathers the facts (today's
total, recent payments, account status) and puts them in a FraudContext.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise


@dataclass(frozen=True)
class FraudDecision:
    approved: bool
    rule: str | None = None
    reason: str | None = None
    block_until: datetime | None = None


@dataclass(frozen=True)
class FraudContext:
    amount: Decimal
    verification_level: str  # "BASIC" or "VERIFIED"
    daily_total: Decimal  # payments already counted today (not rejected/refunded)
    recent_payment_times: list[datetime] = field(default_factory=list)
    account_blocked: bool = False  # blocked by support
    blocked_until: datetime | None = None  # temporary block (velocity)
    now: datetime = field(default_factory=datetime.now)


class FraudRule:
    """One link of the chain. Subclasses implement check()."""

    def __init__(self):
        self._next: FraudRule | None = None

    def set_next(self, rule: "FraudRule") -> "FraudRule":
        self._next = rule
        return rule

    def evaluate(self, context: FraudContext) -> FraudDecision:
        rejection = self.check(context)
        if rejection is not None:
            return rejection  # the chain stops here
        if self._next is not None:
            return self._next.evaluate(context)
        return FraudDecision(approved=True)

    def check(self, context: FraudContext) -> FraudDecision | None:
        """Return a rejection, or None to pass the payment on."""
        raise NotImplementedError


class BlockedAccountRule(FraudRule):
    def check(self, context):
        temporarily_blocked = (
            context.blocked_until is not None and context.now < context.blocked_until
        )
        if context.account_blocked or temporarily_blocked:
            return FraudDecision(
                False, "BLOCKED_ACCOUNT", "Your account is blocked. Please contact support."
            )
        return None


class AmountLimitsRule(FraudRule):
    def __init__(self, minimum: Decimal, maximum: Decimal):
        super().__init__()
        self._min = minimum
        self._max = maximum

    def check(self, context):
        if context.amount < self._min:
            return FraudDecision(
                False, "AMOUNT_LIMITS", f"Minimum payment is {self._min:,.2f} EGP."
            )
        if context.amount > self._max:
            return FraudDecision(
                False,
                "AMOUNT_LIMITS",
                f"Maximum single payment is {self._max:,.2f} EGP.",
            )
        return None


class DailyLimitRule(FraudRule):
    def __init__(self, limits: dict[str, Decimal]):
        super().__init__()
        self._limits = limits

    def check(self, context):
        try:
            limit = self._limits[context.verification_level]
        except KeyError:
            raise ValueError(
                f"Unknown verification level: {context.verification_level}"
            ) from None
        if context.daily_total + context.amount > limit:
            return FraudDecision(
                False,
                "DAILY_LIMIT",
                f"Daily limit of {limit:,.2f} EGP would be exceeded.",
            )
        return None


class VelocityRule(FraudRule):
    def __init__(self, max_payments: int, window_seconds: int, block_minutes: int):
        super().__init__()
        self._max = max_payments
        self._window = timedelta(seconds=window_seconds)
        self._block = timedelta(minutes=block_minutes)

    def check(self, context):
        recent = [t for t in context.recent_payment_times if context.now - t < self._window]
        if len(recent) >= self._max:  # this payment would be one too many
            return FraudDecision(
                False,
                "VELOCITY",
                f"Too many payments: more than {self._max} in "
                f"{int(self._window.total_seconds())} seconds. "
                f"Account blocked for {int(self._block.total_seconds() // 60)} minutes.",
                block_until=context.now + self._block,
            )
        return None


def build_chain(rules: list[FraudRule]) -> FraudRule:
    """Link the rules in the given order and return the first one."""
    if not rules:
        raise ValueError("A fraud chain needs at least one rule")
    for current, following in pairwise(rules):
        current.set_next(following)
    return rules[0]
