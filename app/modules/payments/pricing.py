"""Payment fee calculation based on configured business rules."""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


class FeeConfigurationError(Exception):
    """Raised when a biller has no valid fee configuration."""


def calculate_fee(
    amount: Decimal,
    biller_code: str,
    fees: dict,
) -> Decimal:
    """Calculate a payment fee using the biller's configured fee rule."""

    if amount <= 0:
        raise ValueError("Payment amount must be positive")

    config = fees.get(biller_code.upper())

    if not isinstance(config, dict):
        raise FeeConfigurationError(
            f"No fee configuration for biller: {biller_code}"
        )

    fee_type = config.get("type")

    if fee_type == "fixed":
        fee = Decimal(str(config["value"]))

    elif fee_type == "percentage":
        rate = Decimal(str(config["rate"]))
        minimum = Decimal(str(config["minimum"]))
        fee = max(amount * rate, minimum)

    elif fee_type == "tiered":
        threshold = Decimal(str(config["threshold"]))
        low = Decimal(str(config["low"]))
        high = Decimal(str(config["high"]))
        fee = low if amount <= threshold else high

    else:
        raise FeeConfigurationError(
            f"Unsupported fee type for biller: {biller_code}"
        )

    if fee < 0:
        raise FeeConfigurationError("Fee cannot be negative")

    return fee.quantize(CENT, rounding=ROUND_HALF_UP)
