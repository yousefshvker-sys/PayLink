from decimal import Decimal

import pytest

from app.modules.payments.pricing import (
    FeeConfigurationError,
    calculate_fee,
)

FEES = {
    "ELECTROCO": {"type": "fixed", "value": "2.50"},
    "AQUACO": {"type": "fixed", "value": "2.50"},
    "TOPUPNET": {
        "type": "percentage",
        "rate": "0.015",
        "minimum": "1.00",
    },
    "NETCO": {
        "type": "tiered",
        "threshold": "200.00",
        "low": "2.00",
        "high": "4.00",
    },
}


@pytest.mark.parametrize(
    ("amount", "biller", "expected"),
    [
        ("350.00", "ELECTROCO", "2.50"),
        ("100.00", "AQUACO", "2.50"),
        ("100.00", "TOPUPNET", "1.50"),
        ("20.00", "TOPUPNET", "1.00"),
        ("200.00", "NETCO", "2.00"),
        ("200.01", "NETCO", "4.00"),
    ],
)
def test_calculate_fee(amount, biller, expected):
    result = calculate_fee(Decimal(amount), biller, FEES)

    assert result == Decimal(expected)


def test_biller_code_is_case_insensitive():
    assert calculate_fee(
        Decimal("100.00"), "electroco", FEES
    ) == Decimal("2.50")


def test_unknown_biller_raises_error():
    with pytest.raises(FeeConfigurationError):
        calculate_fee(Decimal("100.00"), "UNKNOWN", FEES)


def test_negative_fee_configuration_is_rejected():
    fees = {"BAD": {"type": "fixed", "value": "-1.00"}}

    with pytest.raises(FeeConfigurationError):
        calculate_fee(Decimal("100.00"), "BAD", fees)


def test_zero_amount_is_rejected():
    with pytest.raises(ValueError):
        calculate_fee(Decimal("0.00"), "ELECTROCO", FEES)
