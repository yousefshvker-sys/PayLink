"""Business rules loaded from configuration, never hard-coded."""
import json
import os
from dataclasses import dataclass
from decimal import Decimal

DEFAULT_PATH = "config/business_rules.json"


@dataclass(frozen=True)
class BusinessRules:
    daily_limit_basic: Decimal
    daily_limit_verified: Decimal
    min_payment: Decimal
    max_payment: Decimal
    fees: dict
    promotion: dict | None
    agent_commission_rate: Decimal
    velocity_max_payments: int
    velocity_window_seconds: int
    velocity_block_minutes: int
    biller_timeout_seconds: int
    unknown_retry_minutes: list[int]
    notification_retries: int


def load_rules(path: str | None = None) -> BusinessRules:
    path = path or os.getenv("RULES_PATH", DEFAULT_PATH)
    with open(path) as f:
        raw = json.load(f)
    limits = raw["limits"]
    velocity = raw["velocity"]
    return BusinessRules(
        daily_limit_basic=Decimal(limits["daily_basic"]),
        daily_limit_verified=Decimal(limits["daily_verified"]),
        min_payment=Decimal(limits["min_payment"]),
        max_payment=Decimal(limits["max_payment"]),
        fees=raw["fees"],
        promotion=raw.get("promotion"),
        agent_commission_rate=Decimal(raw["agent_commission_rate"]),
        velocity_max_payments=velocity["max_payments"],
        velocity_window_seconds=velocity["window_seconds"],
        velocity_block_minutes=velocity["block_minutes"],
        biller_timeout_seconds=raw["biller_timeout_seconds"],
        unknown_retry_minutes=list(raw["unknown_retry_minutes"]),
        notification_retries=raw["notification_retries"],
    )
