import pathlib

import pytest
import yaml

from config_validation import ConfigValidationError, validate_config


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_yaml(name):
    with open(ROOT / name, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_existing_configs_validate():
    assert validate_config(load_yaml("config.yaml"))
    assert validate_config(load_yaml("config.example.yaml"))


def test_rejects_invalid_stock_exchange():
    config = load_yaml("config.example.yaml")
    config["stocks"][0]["exchange"] = "hk"

    with pytest.raises(ConfigValidationError):
        validate_config(config)


def test_rejects_invalid_trading_hours_order():
    config = load_yaml("config.example.yaml")
    config["monitor"]["trading_hours"]["morning_end"] = "9:00"

    with pytest.raises(ConfigValidationError):
        validate_config(config)


def test_rejects_file_output_without_path():
    config = load_yaml("config.example.yaml")
    config["output"].pop("file_path")

    with pytest.raises(ConfigValidationError):
        validate_config(config)


def test_accepts_optional_risk_and_state_sections():
    config = load_yaml("config.example.yaml")
    config["risk"] = {
        "enabled": True,
        "blocked_signal_types": ["intraday_surge"],
        "min_score": 25,
        "allowed_directions": ["long", "short"],
        "max_per_stock_per_day": 3,
        "max_per_direction_per_day": 5,
    }
    config["state"] = {"state_path": ".state.json", "audit_path": "audit.jsonl"}

    assert validate_config(config)


def test_rejects_invalid_risk_section_values():
    config = load_yaml("config.example.yaml")
    config["risk"] = {"enabled": "yes"}

    with pytest.raises(ConfigValidationError):
        validate_config(config)


def test_rejects_invalid_state_paths():
    config = load_yaml("config.example.yaml")
    config["state"] = {"state_path": 123}

    with pytest.raises(ConfigValidationError):
        validate_config(config)
