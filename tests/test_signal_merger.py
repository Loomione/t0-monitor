#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from engine.merging.signal_merger import SignalMerger


class TestSignalMerger:
    def setup_method(self):
        self.merger = SignalMerger({})

    def _make_sig(self, signal_type, stock="603929", score=50, ts=None):
        return {
            "signal": signal_type, "stock": stock, "score": score,
            "ts": ts or "2026-05-14 10:00:00", "direction": "short",
        }

    def test_merge_redundant_pair(self):
        s1 = self._make_sig("t_short_surge", score=72, ts="2026-05-14 10:00:00")
        s2 = self._make_sig("t_short_gap_fade", score=65, ts="2026-05-14 10:00:05")
        result = self.merger.merge([s1, s2])
        assert len(result) == 1
        assert result[0]["signal"] == "t_short_surge"  # higher score kept
        assert "merged_from" in result[0]
        assert "t_short_gap_fade" in result[0]["merged_from"]

    def test_no_merge_different_stocks(self):
        s1 = self._make_sig("t_short_surge", stock="603929", score=72, ts="2026-05-14 10:00:00")
        s2 = self._make_sig("t_short_gap_fade", stock="002475", score=65, ts="2026-05-14 10:00:05")
        result = self.merger.merge([s1, s2])
        assert len(result) == 2  # different stocks, no merge

    def test_no_merge_distant_time(self):
        s1 = self._make_sig("t_short_surge", score=72, ts="2026-05-14 10:00:00")
        s2 = self._make_sig("t_short_gap_fade", score=65, ts="2026-05-14 10:05:00")  # 5 min apart
        result = self.merger.merge([s1, s2])
        assert len(result) == 2  # too far apart

    def test_single_signal_passes_through(self):
        s1 = self._make_sig("t_long_dip")
        result = self.merger.merge([s1])
        assert len(result) == 1
        assert result[0]["signal"] == "t_long_dip"

    def test_three_signals_merge_two(self):
        s1 = self._make_sig("t_short_surge", score=72, ts="2026-05-14 10:00:00")
        s2 = self._make_sig("t_short_gap_fade", score=65, ts="2026-05-14 10:00:03")
        s3 = self._make_sig("t_flow_divergence", score=80, ts="2026-05-14 10:00:06")
        result = self.merger.merge([s1, s2, s3])
        assert len(result) <= 2  # at most: (s1+s2 merged) + s3
