from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.rules import load_rules
from app.modules.fraud.domain import (
    AmountLimitsRule,
    BlockedAccountRule,
    DailyLimitRule,
    FraudContext,
    FraudDecision,
    FraudRule,
    VelocityRule,
    build_chain,
)
from app.modules.fraud.factory import build_fraud_chain

D = Decimal
NOW = datetime(2026, 12, 11, 12, 0, 0, tzinfo=UTC)


def ctx(
    amount="100.00",
    level="BASIC",
    daily_total="0.00",
    recent=(),
    blocked=False,
    blocked_until=None,
) -> FraudContext:
    return FraudContext(
        amount=D(amount),
        verification_level=level,
        daily_total=D(daily_total),
        recent_payment_times=list(recent),
        account_blocked=blocked,
        blocked_until=blocked_until,
        now=NOW,
    )


def seconds_ago(*seconds):
    return [NOW - timedelta(seconds=s) for s in seconds]


# --- blocked account -------------------------------------------------------
def test_manually_blocked_account_is_rejected():
    d = BlockedAccountRule().evaluate(ctx(blocked=True))
    assert not d.approved
    assert d.rule == "BLOCKED_ACCOUNT"
    assert "blocked" in d.reason.lower()


def test_account_with_active_temporary_block_is_rejected():
    d = BlockedAccountRule().evaluate(ctx(blocked_until=NOW + timedelta(minutes=3)))
    assert not d.approved
    assert d.rule == "BLOCKED_ACCOUNT"


def test_temporary_block_ends_at_its_end_time():
    assert BlockedAccountRule().evaluate(ctx(blocked_until=NOW)).approved
    assert BlockedAccountRule().evaluate(ctx(blocked_until=NOW - timedelta(seconds=1))).approved


def test_normal_account_passes_the_blocked_rule():
    assert BlockedAccountRule().evaluate(ctx()).approved


# --- single payment limits ---------------------------------------------------
@pytest.fixture()
def amount_rule():
    return AmountLimitsRule(minimum=D("5.00"), maximum=D("10000.00"))


def test_amount_below_minimum_is_rejected(amount_rule):
    d = amount_rule.evaluate(ctx(amount="4.99"))
    assert not d.approved
    assert d.rule == "AMOUNT_LIMITS"
    assert "Minimum payment" in d.reason
    assert "5.00" in d.reason


def test_amount_above_maximum_is_rejected(amount_rule):
    d = amount_rule.evaluate(ctx(amount="10000.01"))
    assert not d.approved
    assert "Maximum single payment" in d.reason
    assert "10,000.00" in d.reason


@pytest.mark.parametrize("amount", ["5.00", "10000.00"])
def test_amount_limits_are_inclusive(amount_rule, amount):
    assert amount_rule.evaluate(ctx(amount=amount)).approved


# --- daily limit -------------------------------------------------------------
@pytest.fixture()
def daily_rule():
    return DailyLimitRule({"BASIC": D("5000.00"), "VERIFIED": D("30000.00")})


def test_basic_account_may_reach_exactly_its_daily_limit(daily_rule):
    assert daily_rule.evaluate(ctx(amount="1000.00", daily_total="4000.00")).approved


def test_basic_account_cannot_exceed_its_daily_limit(daily_rule):
    d = daily_rule.evaluate(ctx(amount="1000.01", daily_total="4000.00"))
    assert not d.approved
    assert d.rule == "DAILY_LIMIT"
    assert "5,000.00" in d.reason


def test_verified_account_has_a_higher_daily_limit(daily_rule):
    same = {"amount": "1000.00", "daily_total": "5000.00"}
    assert not daily_rule.evaluate(ctx(level="BASIC", **same)).approved
    assert daily_rule.evaluate(ctx(level="VERIFIED", **same)).approved


def test_verified_account_cannot_exceed_30000(daily_rule):
    d = daily_rule.evaluate(ctx(level="VERIFIED", amount="1000.01", daily_total="29000.00"))
    assert not d.approved
    assert "30,000.00" in d.reason


def test_unknown_verification_level_is_a_programming_error(daily_rule):
    with pytest.raises(ValueError, match="GOLD"):
        daily_rule.evaluate(ctx(level="GOLD"))


# --- velocity ------------------------------------------------------------------
@pytest.fixture()
def velocity_rule():
    return VelocityRule(max_payments=5, window_seconds=60, block_minutes=10)


def test_five_payments_in_a_minute_are_allowed(velocity_rule):
    # 4 recent payments: this one is the 5th
    assert velocity_rule.evaluate(ctx(recent=seconds_ago(5, 10, 20, 30))).approved


def test_sixth_payment_in_a_minute_is_rejected_and_blocks_the_account(velocity_rule):
    d = velocity_rule.evaluate(ctx(recent=seconds_ago(5, 10, 20, 30, 40)))
    assert not d.approved
    assert d.rule == "VELOCITY"
    assert d.block_until == NOW + timedelta(minutes=10)
    assert "10 minutes" in d.reason


def test_payments_older_than_the_window_do_not_count(velocity_rule):
    assert velocity_rule.evaluate(ctx(recent=seconds_ago(61, 70, 80, 90, 100))).approved


def test_a_payment_exactly_one_window_ago_is_outside_the_window(velocity_rule):
    assert velocity_rule.evaluate(ctx(recent=seconds_ago(60, 10, 20, 30, 40))).approved


# --- the chain -------------------------------------------------------------------
def test_chain_approves_a_normal_payment():
    d = build_fraud_chain(load_rules("config/business_rules.json")).evaluate(ctx())
    assert d == FraudDecision(approved=True)


def test_chain_built_from_config_uses_the_brief_values():
    chain = build_fraud_chain(load_rules("config/business_rules.json"))
    assert chain.evaluate(ctx(amount="10000.01", level="VERIFIED")).rule == "AMOUNT_LIMITS"
    assert chain.evaluate(ctx(amount="1000.00", daily_total="4500.00")).rule == "DAILY_LIMIT"
    assert chain.evaluate(ctx(recent=seconds_ago(1, 2, 3, 4, 5))).rule == "VELOCITY"


def test_the_first_failing_rule_decides():
    chain = build_fraud_chain(load_rules("config/business_rules.json"))
    d = chain.evaluate(ctx(blocked=True, amount="99999.00"))
    assert d.rule == "BLOCKED_ACCOUNT"


class _Spy(FraudRule):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def check(self, context):
        self.calls += 1


def test_rules_after_a_rejection_are_not_evaluated():
    spy = _Spy()
    chain = build_chain([BlockedAccountRule(), spy])
    assert not chain.evaluate(ctx(blocked=True)).approved
    assert spy.calls == 0


def test_a_new_rule_can_be_added_without_touching_the_others():
    class NoRoundAmounts(FraudRule):
        def check(self, context):
            if context.amount % 1000 == 0:
                return FraudDecision(False, "ROUND_AMOUNT", "Suspicious round amount")

    chain = build_chain([BlockedAccountRule(), NoRoundAmounts()])
    assert chain.evaluate(ctx(amount="1000.00")).rule == "ROUND_AMOUNT"
    assert chain.evaluate(ctx(amount="1234.50")).approved


def test_building_a_chain_without_rules_is_an_error():
    with pytest.raises(ValueError):
        build_chain([])
