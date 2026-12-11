"""Builds the fraud chain from configuration (Factory)."""
from app.core.rules import BusinessRules
from app.modules.fraud.domain import (
    AmountLimitsRule,
    BlockedAccountRule,
    DailyLimitRule,
    FraudRule,
    VelocityRule,
    build_chain,
)


def build_fraud_chain(rules: BusinessRules) -> FraudRule:
    return build_chain(
        [
            BlockedAccountRule(),
            AmountLimitsRule(rules.min_payment, rules.max_payment),
            DailyLimitRule(
                {
                    "BASIC": rules.daily_limit_basic,
                    "VERIFIED": rules.daily_limit_verified,
                }
            ),
            VelocityRule(
                rules.velocity_max_payments,
                rules.velocity_window_seconds,
                rules.velocity_block_minutes,
            ),
        ]
    )
