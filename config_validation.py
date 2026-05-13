#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
from collections.abc import Mapping, Sequence


class ConfigValidationError(ValueError):
    pass


_STOCK_CODE_RE = re.compile(r"^\d{6}$")


def _require_mapping(config: Mapping, key: str) -> Mapping:
    value = config.get(key)
    if not isinstance(value, Mapping):
        raise ConfigValidationError(f"配置缺少必需段: {key}")
    return value


def _require_positive_number(section: Mapping, key: str, path: str) -> None:
    value = section.get(key)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        raise ConfigValidationError(f"{path}.{key} 必须为正数")


def _require_number(section: Mapping, key: str, path: str) -> None:
    value = section.get(key)
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ConfigValidationError(f"{path}.{key} 必须为数字")


def _parse_time(value: object, path: str) -> tuple[int, int]:
    if not isinstance(value, str):
        raise ConfigValidationError(f"{path} 必须为 HH:MM 字符串")
    parts = value.split(":")
    if len(parts) != 2:
        raise ConfigValidationError(f"{path} 必须为 HH:MM 字符串")
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError as exc:
        raise ConfigValidationError(f"{path} 必须为 HH:MM 字符串") from exc
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ConfigValidationError(f"{path} 时间超出范围")
    return hour, minute


def _validate_stocks(config: Mapping) -> None:
    stocks = config.get("stocks")
    if not isinstance(stocks, Sequence) or isinstance(stocks, (str, bytes)) or not stocks:
        raise ConfigValidationError("stocks 必须为非空列表")
    for index, stock in enumerate(stocks):
        if not isinstance(stock, Mapping):
            raise ConfigValidationError(f"stocks[{index}] 必须为对象")
        code = stock.get("code")
        if not isinstance(code, str) or not _STOCK_CODE_RE.match(code):
            raise ConfigValidationError(f"stocks[{index}].code 必须为 6 位股票代码")
        if stock.get("exchange") not in {"sh", "sz"}:
            raise ConfigValidationError(f"stocks[{index}].exchange 必须为 sh 或 sz")


def _validate_monitor(config: Mapping) -> None:
    monitor = _require_mapping(config, "monitor")
    _require_positive_number(monitor, "poll_interval", "monitor")
    _require_positive_number(monitor, "api_timeout", "monitor")
    if "max_quote_age_seconds" in monitor:
        _require_positive_number(monitor, "max_quote_age_seconds", "monitor")
    if "max_consecutive_errors" in monitor:
        _require_positive_number(monitor, "max_consecutive_errors", "monitor")

    hours = monitor.get("trading_hours")
    if not isinstance(hours, Mapping):
        raise ConfigValidationError("monitor.trading_hours 必须为对象")
    morning_start = _parse_time(hours.get("morning_start"), "monitor.trading_hours.morning_start")
    morning_end = _parse_time(hours.get("morning_end"), "monitor.trading_hours.morning_end")
    afternoon_start = _parse_time(hours.get("afternoon_start"), "monitor.trading_hours.afternoon_start")
    afternoon_end = _parse_time(hours.get("afternoon_end"), "monitor.trading_hours.afternoon_end")
    if not (morning_start < morning_end <= afternoon_start < afternoon_end):
        raise ConfigValidationError("monitor.trading_hours 时段顺序无效")


def _validate_output(config: Mapping) -> None:
    output = _require_mapping(config, "output")
    mode = output.get("mode")
    if mode not in {"stdout", "file", "silent"}:
        raise ConfigValidationError("output.mode 必须为 stdout/file/silent")
    if mode == "file" and not output.get("file_path"):
        raise ConfigValidationError("output.file_path 在 file 模式下必填")


def _validate_numeric_thresholds(config: Mapping) -> None:
    signals = _require_mapping(config, "signals")
    for key in (
        "cooldown_seconds",
        "price_hysteresis_pct",
        "volume_spike_ratio",
        "volume_dry_ratio",
        "intraday_drop_pct",
        "intraday_surge_pct",
        "ma_touch_band_pct",
    ):
        _require_number(signals, key, "signals")

    optional_positive = {
        "scoring": ("min_score", "resonance_multiplier", "resonance_cap"),
        "gate": ("min_interval_sec", "max_per_stock_per_hour", "max_total_per_day"),
        "dynamic_cooldown": ("default_cooldown",),
        "merging": ("merge_window_sec",),
    }
    for section_name, keys in optional_positive.items():
        section = config.get(section_name)
        if section is None:
            continue
        if not isinstance(section, Mapping):
            raise ConfigValidationError(f"{section_name} 必须为对象")
        for key in keys:
            if key in section:
                _require_positive_number(section, key, section_name)


def _validate_optional_list_of_strings(section: Mapping, key: str, path: str) -> None:
    value = section.get(key)
    if value is None:
        return
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ConfigValidationError(f"{path}.{key} 必须为字符串列表")
    if not all(isinstance(item, str) for item in value):
        raise ConfigValidationError(f"{path}.{key} 必须为字符串列表")


def _validate_risk(config: Mapping) -> None:
    risk = config.get("risk")
    if risk is None:
        return
    if not isinstance(risk, Mapping):
        raise ConfigValidationError("risk 必须为对象")
    if "enabled" in risk and not isinstance(risk.get("enabled"), bool):
        raise ConfigValidationError("risk.enabled 必须为布尔值")
    _validate_optional_list_of_strings(risk, "blocked_signal_types", "risk")
    _validate_optional_list_of_strings(risk, "allowed_directions", "risk")
    for key in ("min_score", "max_per_stock_per_day", "max_per_direction_per_day"):
        if key in risk:
            _require_positive_number(risk, key, "risk")


def _validate_state(config: Mapping) -> None:
    state = config.get("state")
    if state is None:
        return
    if not isinstance(state, Mapping):
        raise ConfigValidationError("state 必须为对象")
    for key in ("state_path", "audit_path"):
        if key in state and not isinstance(state.get(key), str):
            raise ConfigValidationError(f"state.{key} 必须为字符串")


def validate_config(config: Mapping) -> Mapping:
    if not isinstance(config, Mapping):
        raise ConfigValidationError("配置文件必须为对象")
    _validate_stocks(config)
    _validate_monitor(config)
    _validate_output(config)
    _validate_numeric_thresholds(config)
    _validate_risk(config)
    _validate_state(config)
    return config
