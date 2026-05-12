#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import logging

logger = logging.getLogger(__name__)

LONG_SIGNALS = {
    "add_zone", "stop_loss", "take_profit_1", "take_profit_2", "take_profit_3",
    "t_long_dip", "t_long_gap_fill",
    "t_long_vwap_dip", "t_vwap_break_up",
    "t_volume_dry_stop", "t_volume_surge_confirm",
    "t_bid_support", "t_big_bid", "t_flow_in",
}

SHORT_SIGNALS = {
    "t_short_surge", "t_short_gap_fade", "t_short_tail",
    "t_short_vwap_surge", "t_vwap_break_down",
    "t_ask_pressure", "t_big_ask", "t_flow_out",
}


class SignalScorer:
    BASE_SCORES = {
        "add_zone": 85,
        "stop_loss": 95,
        "take_profit_1": 90,
        "take_profit_2": 85,
        "take_profit_3": 80,
        "t_long_dip": 70,
        "t_short_surge": 70,
        "t_long_vwap_dip": 65,
        "t_short_vwap_surge": 65,
        "t_vwap_break_up": 60,
        "t_vwap_break_down": 60,
        "t_volume_dry_stop": 55,
        "t_volume_surge_confirm": 55,
        "t_bid_support": 50,
        "t_ask_pressure": 50,
        "t_big_bid": 45,
        "t_big_ask": 45,
        "t_flow_in": 50,
        "t_flow_out": 50,
        "t_flow_divergence": 60,
        "t_long_gap_fill": 65,
        "t_short_gap_fade": 65,
        "t_short_tail": 55,
    }

    def __init__(self, config: dict | None = None):
        self.config = config or {}

    def score(self, raw_signal: dict, context: dict) -> dict:
        sig_type = raw_signal.get("signal", "")
        base = self.BASE_SCORES.get(sig_type, 40)

        all_signals = context.get("all_signals", [raw_signal])
        resonance = self._calc_resonance(raw_signal, all_signals)
        market_align = self._calc_market_alignment(raw_signal, context)
        time_weight = self._calc_time_weight(context.get("now", datetime.datetime.now()))
        vol_price = self._calc_vol_price_alignment(raw_signal, context)

        score = base * resonance * market_align * time_weight * vol_price
        score = max(0, min(100, round(score)))

        return {
            **raw_signal,
            "score": score,
            "score_detail": {
                "base": base,
                "resonance": resonance,
                "market_align": market_align,
                "time_weight": time_weight,
                "vol_price": vol_price,
            },
            "direction": self._signal_direction(sig_type),
        }

    def _signal_direction(self, sig_type: str) -> str:
        if sig_type in LONG_SIGNALS:
            return "long"
        if sig_type in SHORT_SIGNALS:
            return "short"
        return "neutral"

    def _calc_resonance(self, sig: dict, all_signals: list[dict]) -> float:
        direction = self._signal_direction(sig.get("signal", ""))
        same_dir = 0
        opp_dir = 0
        for s in all_signals:
            if s is sig:
                continue
            d = self._signal_direction(s.get("signal", ""))
            if d == direction:
                same_dir += 1
            elif d != "neutral":
                opp_dir += 1
        if opp_dir > 0:
            return 0.5
        multiplier = {0: 1.0, 1: 1.3, 2: 1.6}
        return multiplier.get(same_dir, 2.0)

    def _calc_market_alignment(self, sig: dict, context: dict) -> float:
        sig_type = sig.get("signal", "")
        direction = self._signal_direction(sig_type)
        market_change = context.get("market_5min_change", 0.0)

        if direction == "long":
            if market_change < -0.5:
                return 0.3
            if market_change < -0.1:
                return 0.7
            if market_change <= 0.1:
                return 1.0
            if market_change <= 0.5:
                return 1.1
            if market_change > 0.8:
                return 1.3
            return 1.1

        if direction == "short":
            if market_change < -0.5:
                return 1.3
            if market_change < -0.1:
                return 1.1
            if market_change <= 0.1:
                return 1.0
            if market_change <= 0.5:
                return 0.7
            if market_change > 0.8:
                return 0.3
            return 0.7

        return 1.0

    def _calc_time_weight(self, now: datetime.datetime) -> float:
        minute = now.hour * 60 + now.minute

        if minute < 600:
            return 1.0
        if minute < 600 + 30:
            return 0.5
        if minute < 690:
            return 1.1
        if minute < 840:
            return 1.0
        if minute < 870:
            return 1.2
        if minute < 900:
            return 0.8
        return 1.0

    def _calc_vol_price_alignment(self, sig: dict, context: dict) -> float:
        sig_type = sig.get("signal", "")
        direction = self._signal_direction(sig_type)
        price_change = context.get("intraday_pct", 0.0)
        volume_ratio = context.get("volume_ratio", 1.0)

        if direction == "long":
            if price_change > 0 and volume_ratio > 1.2:
                return 1.5
            if price_change < 0 and volume_ratio < 0.8:
                return 1.3
            if price_change > 0 and volume_ratio < 0.8:
                return 0.5
            if price_change < 0 and volume_ratio > 1.2:
                return 0.4
            return 1.0

        if direction == "short":
            if price_change < 0 and volume_ratio > 1.2:
                return 1.4
            if price_change > 0 and volume_ratio < 0.8:
                return 1.2
            return 1.0

        return 1.0
