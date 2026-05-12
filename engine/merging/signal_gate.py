#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import time
import logging

logger = logging.getLogger(__name__)


class SignalGate:
    def __init__(self, config: dict | None = None):
        cfg = config or {}
        gate_cfg = cfg.get("gate", {})

        self.min_interval_seconds = gate_cfg.get("min_interval_sec", 90)
        self.max_per_stock_per_hour = gate_cfg.get("max_per_stock_per_hour", 3)
        self.max_total_per_day = gate_cfg.get("max_total_per_day", 20)

        self._last_signal_ts: dict[str, float] = {}
        self._hourly_counts: dict[str, list[float]] = {}
        self._daily_total = 0

    def can_pass(self, signal: dict) -> bool:
        stock = signal.get("stock", "")
        now = time.time()

        last = self._last_signal_ts.get(stock, 0)
        if now - last < self.min_interval_seconds:
            return False

        hour_ago = now - 3600
        self._hourly_counts.setdefault(stock, [])
        self._hourly_counts[stock] = [
            t for t in self._hourly_counts[stock] if t > hour_ago
        ]
        if len(self._hourly_counts[stock]) >= self.max_per_stock_per_hour:
            return False

        if self._daily_total >= self.max_total_per_day:
            return False

        self._last_signal_ts[stock] = now
        self._hourly_counts[stock].append(now)
        self._daily_total += 1
        return True

    def reset_daily(self):
        self._daily_total = 0
        self._hourly_counts.clear()
        self._last_signal_ts.clear()
