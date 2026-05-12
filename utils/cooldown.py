#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import time
import logging

logger = logging.getLogger(__name__)

BASE_COOLDOWN = {
    "add_zone": 600,
    "stop_loss": 300,
    "take_profit_1": 600,
    "take_profit_2": 600,
    "take_profit_3": 600,
    "t_long_dip": 300,
    "t_short_surge": 300,
    "t_bid_support": 120,
    "t_flow_divergence": 600,
}


class SignalCooldown:
    def __init__(self, cooldown_seconds: int = 1800, hysteresis_pct: float = 0.5):
        self.cooldown_seconds = cooldown_seconds
        self.hysteresis_pct = hysteresis_pct
        self._records: dict = {}

    def can_fire(self, signal_key: str, price: float) -> bool:
        record = self._records.get(signal_key)
        if record is None:
            return True
        elapsed = time.time() - record["ts"]
        if elapsed >= self.cooldown_seconds:
            return True
        change_pct = abs(price - record["price"]) / record["price"] * 100
        if change_pct >= self.hysteresis_pct:
            return True
        return False

    def record_fire(self, signal_key: str, price: float):
        self._records[signal_key] = {"ts": time.time(), "price": price}


class DynamicCooldown(SignalCooldown):
    def __init__(self, config: dict | None = None):
        cfg = config or {}
        dc_cfg = cfg.get("dynamic_cooldown", {})
        super().__init__(
            cooldown_seconds=dc_cfg.get("default_cooldown", 300),
            hysteresis_pct=cfg.get("signals", {}).get("price_hysteresis_pct", 0.5),
        )
        self.base_cooldown = dict(BASE_COOLDOWN)
        self.base_cooldown.update(dc_cfg.get("signal_overrides", {}))

    def get_cooldown(self, signal_type: str, score: float = 0, same_day_count: int = 0) -> int:
        base = self.base_cooldown.get(signal_type, 300)
        if score >= 80:
            base = max(120, base // 2)
        elif score >= 60:
            base = max(180, int(base * 0.8))
        elif score < 30:
            base = min(1800, base * 2)
        multiplier = 1 + same_day_count * 0.2
        return int(base * multiplier)
