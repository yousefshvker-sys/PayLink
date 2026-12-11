"""Fee calculation (Strategy pattern). Pure domain: no database, no framework."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    """Round to 2 decimals, half up. All money goes through here."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class FeeStrategy(Protocol):
    def calculate(self, amount: Decimal) -> Decimal: ...


@dataclass(frozen=True)
class FixedFee:
    value: Decimal

    def calculate(self, amount: Decimal) -> Decimal:
        return money(self.value)


@dataclass(frozen=True)
class PercentageFee:
    rate: Decimal
    minimum: Decimal

    def calculate(self, amount: Decimal) -> Decimal:
        return max(money(amount * self.rate), money(self.minimum))


@dataclass(frozen=True)
class TieredFee:
    threshold: Decimal
    low: Decimal
    high: Decimal

    def calculate(self, amount: Decimal) -> Decimal:
        return money(self.low if amount <= self.threshold else self.high)


@dataclass(frozen=True)
class Promotion:
    biller_code: str
    start: date
    end: date

    def applies(self, biller_code: str, on: date) -> bool:
        return biller_code == self.biller_code and self.start <= on <= self.end


class FeeCalculator:
    def __init__(
        self,
        strategies: dict[str, FeeStrategy],
        promotion: Promotion | None = None,
    ):
        self._strategies = strategies
        self._promotion = promotion

    def fee_for(self, biller_code: str, amount: Decimal, on: date) -> Decimal:
        strategy = self._strategies[biller_code]  # KeyError if unknown biller
        if self._promotion and self._promotion.applies(biller_code, on):
            return money(Decimal(0))
        return strategy.calculate(amount)


def agent_commission(fee: Decimal, rate: Decimal) -> Decimal:
    return money(fee * rate)
