#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import logging

logger = logging.getLogger(__name__)


class SignalMerger:
    MERGE_GROUPS = [
        {"t_short_surge", "t_short_gap_fade"},
        {"t_volume_surge_confirm", "t_long_dip"},
        {"t_bid_support", "t_big_bid"},
        {"t_ask_pressure", "t_big_ask"},
        {"t_flow_in", "t_flow_divergence"},
    ]

    TIME_WINDOW_SEC = 10

    def __init__(self, config: dict | None = None):
        self.config = config or {}
        self.window = self.config.get("merge_window_sec", self.TIME_WINDOW_SEC)

    def merge(self, signals: list[dict]) -> list[dict]:
        if len(signals) <= 1:
            return signals[:] if signals else []

        sorted_sigs = sorted(signals, key=lambda x: x.get("ts", 0))

        groups = []
        current_group = [sorted_sigs[0]]
        for s in sorted_sigs[1:]:
            last = current_group[-1]
            if s.get("stock") == last.get("stock") and self._time_diff(s, last) <= self.window:
                current_group.append(s)
            else:
                groups.append(current_group)
                current_group = [s]
        groups.append(current_group)

        merged = []
        for group in groups:
            best, absorbed = self._merge_group(group)
            if absorbed:
                best["merged_from"] = absorbed
                best["msg"] = best.get("msg", "") + f" | 合并了 {', '.join(absorbed)}"
            merged.append(best)

        return merged

    @staticmethod
    def _time_diff(a: dict, b: dict) -> float:
        def _to_epoch(ts_val) -> float:
            if isinstance(ts_val, (int, float)):
                return float(ts_val)
            if isinstance(ts_val, str):
                try:
                    dt = datetime.datetime.strptime(ts_val, "%Y-%m-%d %H:%M:%S")
                    return dt.timestamp()
                except ValueError:
                    pass
            return 0.0
        ta = _to_epoch(a.get("ts", 0))
        tb = _to_epoch(b.get("ts", 0))
        return abs(ta - tb)

    def _merge_group(self, group: list[dict]) -> tuple[dict, list[str]]:
        if len(group) == 1:
            return group[0], []

        best = max(group, key=lambda s: s.get("score", 0))
        absorbed = []

        for s in group:
            if s is best:
                continue
            pair = {best.get("signal", ""), s.get("signal", "")}
            for merge_set in self.MERGE_GROUPS:
                if pair.issubset(merge_set) or pair == merge_set:
                    absorbed.append(s.get("signal", ""))
                    break

        return best, absorbed
