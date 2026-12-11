"""Builds fee strategies from configuration (Factory)."""
from datetime import date
from decimal import Decimal

from app.core.rules import BusinessRules
from app.modules.fees.domain import (
    FeeCalculator,
    FeeStrategy,
    FixedFee,
    PercentageFee,
    Promotion,
    TieredFee,
)


def _build_strategy(cfg: dict) -> FeeStrategy:
    kind = cfg["type"]
    if kind == "fixed":
        return FixedFee(Decimal(cfg["value"]))
    if kind == "percentage":
        return PercentageFee(Decimal(cfg["rate"]), Decimal(cfg["minimum"]))
    if kind == "tiered":
        return TieredFee(
            Decimal(cfg["threshold"]), Decimal(cfg["low"]), Decimal(cfg["high"])
        )
    raise ValueError(f"Unknown fee type: {kind}")


def build_fee_calculator(rules: BusinessRules) -> FeeCalculator:
    strategies = {code: _build_strategy(cfg) for code, cfg in rules.fees.items()}
    promo = None
    if rules.promotion:
        p = rules.promotion
        promo = Promotion(
            p["biller_code"],
            date.fromisoformat(p["start"]),
            date.fromisoformat(p["end"]),
        )
    return FeeCalculator(strategies, promo)
