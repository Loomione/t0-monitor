#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
from engine.scoring.signal_scorer import SignalScorer


class TestSignalScorer:
    def setup_method(self):
        self.scorer = SignalScorer({"signals": {}})

    def _make_ctx(self, market=0.0, intraday=0.0, vr=1.0, signals=None):
        return {
            "market_5min_change": market,
            "intraday_pct": intraday,
            "volume_ratio": vr,
            "all_signals": signals or [],
            "now": datetime.datetime(2026, 5, 14, 10, 30, 0),
        }

    def _make_sig(self, signal_type, stock="603929"):
        return {"signal": signal_type, "stock": stock, "price": 200.0, "level": "medium"}

    def test_score_has_required_fields(self):
        sig = self._make_sig("t_long_vwap_dip")
        ctx = self._make_ctx(signals=[sig])
        result = self.scorer.score(sig, ctx)
        assert "score" in result
        assert "score_detail" in result
        assert "direction" in result
        assert 0 <= result["score"] <= 100

    def test_long_signal_direction(self):
        sig = self._make_sig("t_long_vwap_dip")
        ctx = self._make_ctx(signals=[sig])
        result = self.scorer.score(sig, ctx)
        assert result["direction"] == "long"

    def test_short_signal_direction(self):
        sig = self._make_sig("t_short_vwap_surge")
        ctx = self._make_ctx(signals=[sig])
        result = self.scorer.score(sig, ctx)
        assert result["direction"] == "short"

    def test_hard_rule_high_base_score(self):
        sig = self._make_sig("stop_loss")
        ctx = self._make_ctx(signals=[sig])
        result = self.scorer.score(sig, ctx)
        assert result["score_detail"]["base"] >= 90  # stop_loss is critical

    def test_market_align_drops_long_in_downtrend(self):
        sig = self._make_sig("t_long_vwap_dip")
        ctx_neutral = self._make_ctx(market=0.0, signals=[sig])
        ctx_drop = self._make_ctx(market=-0.8, signals=[sig])
        score_neutral = self.scorer.score(sig, ctx_neutral)["score"]
        score_drop = self.scorer.score(sig, ctx_drop)["score"]
        assert score_drop < score_neutral, f"drop={score_drop} >= neutral={score_neutral}"

    def test_resonance_increases_with_more_signals(self):
        sig1 = self._make_sig("t_long_vwap_dip")
        sig2 = self._make_sig("t_flow_in")
        sig3 = self._make_sig("t_bid_support")
        ctx1 = self._make_ctx(signals=[sig1])
        ctx3 = self._make_ctx(signals=[sig1, sig2, sig3])
        r1 = self.scorer._calc_resonance(sig1, [sig1])
        r3 = self.scorer._calc_resonance(sig1, [sig1, sig2, sig3])
        assert r3 > r1, f"3 signals resonance={r3} <= 1 signal={r1}"

    def test_time_weight_morning_higher_than_opening(self):
        sig = self._make_sig("t_long_vwap_dip")
        ctx_open = {"now": datetime.datetime(2026, 5, 14, 9, 45, 0)}
        ctx_morn = {"now": datetime.datetime(2026, 5, 14, 10, 30, 0)}
        tw_open = self.scorer._calc_time_weight(ctx_open["now"])
        tw_morn = self.scorer._calc_time_weight(ctx_morn["now"])
        assert tw_morn > tw_open, f"morning={tw_morn} <= opening={tw_open}"
