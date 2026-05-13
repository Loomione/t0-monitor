#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from datetime import datetime
from collections.abc import Mapping


class RiskManager:
    def __init__(self, config: Mapping | None = None):
        cfg = config or {}
        risk_cfg = cfg.get("risk", {}) if isinstance(cfg, Mapping) else {}
        self.enabled = risk_cfg.get("enabled", True)
        self.blocked_signal_types = set(risk_cfg.get("blocked_signal_types", []) or [])
        self.min_score = risk_cfg.get("min_score")
        self.allowed_directions = risk_cfg.get("allowed_directions")
        self.max_per_stock_per_day = risk_cfg.get("max_per_stock_per_day")
        self.max_per_direction_per_day = risk_cfg.get("max_per_direction_per_day")

    def assess(self, signal: dict, state_counts: dict | None = None) -> dict:
        checked_at = datetime.now().isoformat(timespec="seconds")
        reasons: list[str] = []
        if not self.enabled:
            return {"risk_status": "passed", "risk_reasons": reasons, "risk_checked_at": checked_at}

        signal_type = signal.get("signal")
        direction = signal.get("direction")

        if signal_type in self.blocked_signal_types:
            reasons.append(f"blocked_signal_type:{signal_type}")

        if self.allowed_directions is not None:
            allowed = set(self.allowed_directions or [])
            if direction not in allowed:
                reasons.append(f"direction_not_allowed:{direction}")

        if signal_type != "stop_loss" and self.min_score is not None:
            score = signal.get("score")
            if not isinstance(score, (int, float)) or isinstance(score, bool) or score < self.min_score:
                reasons.append(f"score_below_min:{score}")

        counts = state_counts or {}
        stock_counts = counts.get("per_stock", {}) or {}
        direction_counts = counts.get("per_direction", {}) or {}
        stock = signal.get("stock")

        if self.max_per_stock_per_day is not None and stock_counts.get(str(stock), 0) >= self.max_per_stock_per_day:
            reasons.append(f"max_per_stock_per_day:{stock}")

        if self.max_per_direction_per_day is not None and direction_counts.get(str(direction), 0) >= self.max_per_direction_per_day:
            reasons.append(f"max_per_direction_per_day:{direction}")

        return {
            "risk_status": "blocked" if reasons else "passed",
            "risk_reasons": reasons,
            "risk_checked_at": checked_at,
        }
