from datetime import date
from decimal import Decimal

import pytest

from app.modules.fees.domain import (
    FeeCalculator,
    FixedFee,
    PercentageFee,
    Promotion,
    TieredFee,
    agent_commission,
)

D = Decimal


def test_fixed_fee_does_not_depend_on_amount():
    fee = FixedFee(D("2.50"))
    assert fee.calculate(D("350.00")) == D("2.50")
    assert fee.calculate(D("5.00")) == D("2.50")


def test_percentage_fee_is_a_share_of_the_amount():
    fee = PercentageFee(rate=D("0.015"), minimum=D("1.00"))
    assert fee.calculate(D("200.00")) == D("3.00")


def test_percentage_fee_never_goes_below_minimum():
    fee = PercentageFee(rate=D("0.015"), minimum=D("1.00"))
    assert fee.calculate(D("10.00")) == D("1.00")  # 0.15 -> 1.00


def test_percentage_fee_rounds_half_up_to_two_decimals():
    fee = PercentageFee(rate=D("0.015"), minimum=D("1.00"))
    assert fee.calculate(D("333.33")) == D("5.00")  # 4.99995 -> 5.00
    assert fee.calculate(D("100.10")) == D("1.50")  # 1.5015 -> 1.50


def test_tiered_fee_low_tier_up_to_threshold_inclusive():
    fee = TieredFee(threshold=D("200.00"), low=D("2.00"), high=D("4.00"))
    assert fee.calculate(D("5.00")) == D("2.00")
    assert fee.calculate(D("200.00")) == D("2.00")


def test_tiered_fee_high_tier_above_threshold():
    fee = TieredFee(threshold=D("200.00"), low=D("2.00"), high=D("4.00"))
    assert fee.calculate(D("200.01")) == D("4.00")


@pytest.fixture()
def strategies():
    return {
        "ELECTROCO": FixedFee(D("2.50")),
        "AQUACO": FixedFee(D("2.50")),
        "TOPUPNET": PercentageFee(D("0.015"), D("1.00")),
        "NETCO": TieredFee(D("200.00"), D("2.00"), D("4.00")),
    }


def test_calculator_uses_the_strategy_of_the_biller(strategies):
    calc = FeeCalculator(strategies)
    assert calc.fee_for("ELECTROCO", D("350.00"), date(2026, 12, 10)) == D("2.50")
    assert calc.fee_for("TOPUPNET", D("200.00"), date(2026, 12, 10)) == D("3.00")
    assert calc.fee_for("NETCO", D("500.00"), date(2026, 12, 10)) == D("4.00")


def test_calculator_rejects_unknown_biller(strategies):
    with pytest.raises(KeyError):
        FeeCalculator(strategies).fee_for("UNKNOWN", D("10"), date(2026, 12, 10))


def test_promotion_makes_fee_zero_for_chosen_biller_inside_period(strategies):
    promo = Promotion("ELECTROCO", date(2026, 12, 1), date(2026, 12, 31))
    calc = FeeCalculator(strategies, promo)
    assert calc.fee_for("ELECTROCO", D("350.00"), date(2026, 12, 10)) == D("0.00")


def test_promotion_boundaries_are_inclusive(strategies):
    promo = Promotion("ELECTROCO", date(2026, 12, 1), date(2026, 12, 31))
    calc = FeeCalculator(strategies, promo)
    assert calc.fee_for("ELECTROCO", D("350"), date(2026, 12, 1)) == D("0.00")
    assert calc.fee_for("ELECTROCO", D("350"), date(2026, 12, 31)) == D("0.00")


def test_promotion_does_not_apply_outside_period(strategies):
    promo = Promotion("ELECTROCO", date(2026, 12, 1), date(2026, 12, 31))
    calc = FeeCalculator(strategies, promo)
    assert calc.fee_for("ELECTROCO", D("350"), date(2026, 11, 30)) == D("2.50")
    assert calc.fee_for("ELECTROCO", D("350"), date(2027, 1, 1)) == D("2.50")


def test_promotion_does_not_apply_to_other_billers(strategies):
    promo = Promotion("ELECTROCO", date(2026, 12, 1), date(2026, 12, 31))
    calc = FeeCalculator(strategies, promo)
    assert calc.fee_for("AQUACO", D("350"), date(2026, 12, 10)) == D("2.50")


def test_agent_commission_is_40_percent_of_fee():
    assert agent_commission(D("2.50"), D("0.40")) == D("1.00")
    assert agent_commission(D("4.00"), D("0.40")) == D("1.60")


def test_agent_commission_rounds_half_up():
    assert agent_commission(D("3.33"), D("0.40")) == D("1.33")  # 1.332
    assert agent_commission(D("0.00"), D("0.40")) == D("0.00")
