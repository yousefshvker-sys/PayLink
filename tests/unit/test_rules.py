import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.rules import load_rules
from app.modules.fees.factory import build_fee_calculator

D = Decimal
TODAY = date(2026, 12, 10)


def write_rules(tmp_path, **overrides):
    data = json.loads(Path("config/business_rules.json").read_text())
    data.update(overrides)
    path = tmp_path / "rules.json"
    path.write_text(json.dumps(data))
    return path


def test_default_rules_match_the_project_brief():
    rules = load_rules("config/business_rules.json")
    assert rules.daily_limit_basic == D("5000.00")
    assert rules.daily_limit_verified == D("30000.00")
    assert rules.min_payment == D("5.00")
    assert rules.max_payment == D("10000.00")
    assert rules.agent_commission_rate == D("0.40")
    assert rules.velocity_max_payments == 5
    assert rules.velocity_window_seconds == 60
    assert rules.velocity_block_minutes == 10
    assert rules.biller_timeout_seconds == 10
    assert rules.unknown_retry_minutes == [1, 5, 15]
    assert rules.notification_retries == 3


def test_fee_calculator_is_built_from_config():
    rules = load_rules("config/business_rules.json")
    calc = build_fee_calculator(rules)
    assert calc.fee_for("ELECTROCO", D("350.00"), TODAY) == D("2.50")
    assert calc.fee_for("TOPUPNET", D("200.00"), TODAY) == D("3.00")
    assert calc.fee_for("NETCO", D("201.00"), TODAY) == D("4.00")


def test_changing_config_changes_fee_without_changing_code(tmp_path):
    fees = {"ELECTROCO": {"type": "fixed", "value": "3.00"}}
    rules = load_rules(write_rules(tmp_path, fees=fees))
    calc = build_fee_calculator(rules)
    assert calc.fee_for("ELECTROCO", D("350.00"), TODAY) == D("3.00")


def test_promotion_is_read_from_config(tmp_path):
    promo = {"biller_code": "ELECTROCO", "start": "2026-12-01", "end": "2026-12-31"}
    calc = build_fee_calculator(load_rules(write_rules(tmp_path, promotion=promo)))
    assert calc.fee_for("ELECTROCO", D("350.00"), TODAY) == D("0.00")
    assert calc.fee_for("AQUACO", D("350.00"), TODAY) == D("2.50")


def test_unknown_fee_type_is_rejected(tmp_path):
    fees = {"ELECTROCO": {"type": "magic", "value": "1"}}
    rules = load_rules(write_rules(tmp_path, fees=fees))
    with pytest.raises(ValueError, match="magic"):
        build_fee_calculator(rules)
