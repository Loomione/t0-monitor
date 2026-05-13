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
