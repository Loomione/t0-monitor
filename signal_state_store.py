#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import os
from datetime import date, datetime
from collections.abc import Mapping


class SignalStateStore:
    def __init__(self, state_path: str = ".t0-monitor-state.json", audit_path: str = "signals.audit.jsonl"):
        self.state_path = state_path
        self.audit_path = audit_path
        self._state = self._load_state()
        self._reset_if_new_day()

    @classmethod
    def from_config(cls, config: Mapping | None = None):
        cfg = config or {}
        state_cfg = cfg.get("state", {}) if isinstance(cfg, Mapping) else {}
        return cls(
            state_path=state_cfg.get("state_path", ".t0-monitor-state.json"),
            audit_path=state_cfg.get("audit_path", "signals.audit.jsonl"),
        )

    def _today(self) -> str:
        return date.today().isoformat()

    def _fresh_state(self) -> dict:
        return {
            "seen_signal_ids": [],
            "daily": {
                "date": self._today(),
                "per_stock": {},
                "per_direction": {},
            },
        }

    def _load_state(self) -> dict:
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return self._fresh_state()
        if not isinstance(state, dict):
            return self._fresh_state()
        state.setdefault("seen_signal_ids", [])
        if not isinstance(state["seen_signal_ids"], list):
            state["seen_signal_ids"] = []
        daily = state.setdefault("daily", {})
        if not isinstance(daily, dict):
            state["daily"] = self._fresh_state()["daily"]
            return state
        daily.setdefault("date", self._today())
        daily.setdefault("per_stock", {})
        daily.setdefault("per_direction", {})
        if not isinstance(daily["per_stock"], dict):
            daily["per_stock"] = {}
        if not isinstance(daily["per_direction"], dict):
            daily["per_direction"] = {}
        return state

    def _reset_if_new_day(self) -> None:
        if self._state.get("daily", {}).get("date") != self._today():
            self._state["daily"] = {"date": self._today(), "per_stock": {}, "per_direction": {}}
            self.save()

    def save(self) -> None:
        directory = os.path.dirname(os.path.abspath(self.state_path))
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump(self._state, f, ensure_ascii=False, indent=2, sort_keys=True)

    def has_seen(self, signal_id: str) -> bool:
        self._reset_if_new_day()
        return signal_id in set(self._state.get("seen_signal_ids", []))

    def mark_seen(self, signal_id: str) -> None:
        self._reset_if_new_day()
        seen = self._state.setdefault("seen_signal_ids", [])
        if signal_id not in seen:
            seen.append(signal_id)
            self.save()

    def daily_counts(self) -> dict:
        self._reset_if_new_day()
        daily = self._state["daily"]
        return {
            "per_stock": dict(daily.get("per_stock", {})),
            "per_direction": dict(daily.get("per_direction", {})),
        }

    def record_approved(self, signal: dict) -> None:
        self._reset_if_new_day()
        daily = self._state["daily"]
        stock = str(signal.get("stock", ""))
        direction = str(signal.get("direction", ""))
        daily["per_stock"][stock] = daily["per_stock"].get(stock, 0) + 1
        daily["per_direction"][direction] = daily["per_direction"].get(direction, 0) + 1
        self.save()

    def append_audit(self, event_type: str, payload: dict | None = None) -> None:
        event = {
            "event_type": event_type,
            "audit_at": datetime.now().isoformat(timespec="seconds"),
        }
        if payload:
            event.update(payload)
        directory = os.path.dirname(os.path.abspath(self.audit_path))
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(self.audit_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
