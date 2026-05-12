from unittest.mock import MagicMock

from engine.t_patterns import TPatternChecker


def make_quote(price=200.0, prev_close=206.0, open_=202.22, high=206.66,
               low=198.01, volume=39610, avg_price=0.0, volume_ratio=0.0,
               outer_vol=0, inner_vol=0, code="603929", name="亚翔集成",
               bid_vol_1=0, bid_vol_2=0, bid_vol_3=0, bid_vol_4=0, bid_vol_5=0,
               ask_vol_1=0, ask_vol_2=0, ask_vol_3=0, ask_vol_4=0, ask_vol_5=0):
    return {
        "code": code, "name": name,
        "price": price, "prev_close": prev_close,
        "open": open_, "high": high, "low": low,
        "volume": volume,
        "change_pct": (price - prev_close) / prev_close * 100,
        "change_amount": price - prev_close,
        "avg_price": avg_price,
        "volume_ratio": volume_ratio,
        "outer_vol": outer_vol, "inner_vol": inner_vol,
        "bid_vol_1": bid_vol_1, "bid_vol_2": bid_vol_2,
        "bid_vol_3": bid_vol_3, "bid_vol_4": bid_vol_4,
        "bid_vol_5": bid_vol_5,
        "ask_vol_1": ask_vol_1, "ask_vol_2": ask_vol_2,
        "ask_vol_3": ask_vol_3, "ask_vol_4": ask_vol_4,
        "ask_vol_5": ask_vol_5,
    }


def make_history(count=100, start_vol=0, step_vol=100, price=200.0):
    hist = []
    for i in range(count):
        hist.append({
            "ts": f"2026-05-14 09:{30 + i % 60:02d}:00",
            "price": price, "volume": start_vol + i * step_vol,
        })
    return hist


class TestTPatternChecker:
    def setup_method(self):
        self.cooldown = MagicMock()
        self.cooldown.can_fire.return_value = True
        self.config = {
            "t_patterns": {
                "enabled": True,
                "dip_pct": -3.0,
                "bounce_pct": 1.5,
                "gap_down_pct": -2.0,
                "surge_pct": 6.0,
                "fade_pct": -2.0,
                "gap_up_pct": 3.0,
                "tail_surge_pct": 3.0,
                "tail_time": "14:30",
                "gap_fill_band_pct": 0.3,
            },
            "signals": {
                "vwap_dip_pct": -1.8,
                "vwap_surge_pct": 1.8,
                "bid_ask_imbalance": 1.8,
                "big_order_multiplier": 10,
                "flow_in_ratio": 1.3,
                "flow_out_ratio": 1.3,
                "bid_ask_diff_pct": 30.0,
                "vol_dry_stop_drop": -1.5,
                "vol_dry_stop_vr": 0.8,
                "vol_surge_confirm_rise": 0.5,
                "vol_surge_confirm_vr": 2.0,
                "market_drop_filter": -0.5,
                "market_surge_filter": 0.8,
                "dip_bounce_min_vr": 0.8,
                "surge_fade_min_vr": 1.0,
            },
            "stocks": [
                {"code": "603929", "name": "亚翔集成", "ma_windows": [5, 10, 20]},
            ],
        }
        self.checker = TPatternChecker(self.config, self.cooldown)
        self.checker.set_market_context(None)

    # ━━━ VWAP 信号 ━━━

    def test_t_long_vwap_dip(self):
        quote = make_quote(price=195.0, avg_price=200.0, low=190.0)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_long_vwap_dip" in [s["signal"] for s in signals]

    def test_t_long_vwap_dip_not_recovered(self):
        quote = make_quote(price=195.0, avg_price=200.0, low=194.5)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_long_vwap_dip" not in sigs

    def test_t_long_vwap_dip_not_dip_enough(self):
        quote = make_quote(price=198.0, avg_price=200.0, low=190.0)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_long_vwap_dip" not in sigs

    def test_t_short_vwap_surge(self):
        quote = make_quote(price=208.0, avg_price=200.0, high=215.0)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_short_vwap_surge" in [s["signal"] for s in signals]

    def test_t_short_vwap_surge_not_faded(self):
        quote = make_quote(price=208.0, avg_price=200.0, high=208.5)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_short_vwap_surge" not in sigs

    def test_t_vwap_break_up(self):
        quote = make_quote(price=202.0, avg_price=200.0)
        hist = make_history()
        self.checker._prev_above_vwap["603929"] = False
        signals = self.checker.check(quote, hist)
        assert "t_vwap_break_up" in [s["signal"] for s in signals]
        assert self.checker._prev_above_vwap["603929"] is True

    def test_t_vwap_break_down(self):
        quote = make_quote(price=198.0, avg_price=200.0)
        hist = make_history()
        self.checker._prev_above_vwap["603929"] = True
        signals = self.checker.check(quote, hist)
        assert "t_vwap_break_down" in [s["signal"] for s in signals]
        assert self.checker._prev_above_vwap["603929"] is False

    def test_t_vwap_no_break_on_first_call(self):
        quote = make_quote(price=202.0, avg_price=200.0)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_vwap_break_up" not in sigs

    # ━━━ 量比信号 ━━━

    def test_t_volume_dry_stop(self):
        quote = make_quote(price=190.0, prev_close=200.0, volume_ratio=0.5)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_volume_dry_stop" in [s["signal"] for s in signals]

    def test_t_volume_dry_stop_not_dry(self):
        quote = make_quote(price=190.0, prev_close=200.0, volume_ratio=1.5)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_volume_dry_stop" not in sigs

    def test_t_volume_surge_confirm(self):
        quote = make_quote(price=208.0, prev_close=206.0, volume_ratio=2.5)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_volume_surge_confirm" in [s["signal"] for s in signals]

    def test_t_volume_surge_confirm_low_vr(self):
        quote = make_quote(price=208.0, prev_close=206.0, volume_ratio=1.0)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_volume_surge_confirm" not in sigs

    # ━━━ 盘口信号 ━━━

    def test_t_bid_support(self):
        quote = make_quote(bid_vol_1=5000, bid_vol_2=3000, bid_vol_3=2000,
                           bid_vol_4=1000, bid_vol_5=1000,
                           ask_vol_1=1000, ask_vol_2=500, ask_vol_3=500,
                           ask_vol_4=500, ask_vol_5=500)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_bid_support" in [s["signal"] for s in signals]

    def test_t_ask_pressure(self):
        quote = make_quote(bid_vol_1=500, bid_vol_2=300, bid_vol_3=200,
                           bid_vol_4=100, bid_vol_5=100,
                           ask_vol_1=5000, ask_vol_2=3000, ask_vol_3=2000,
                           ask_vol_4=1000, ask_vol_5=1000)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_ask_pressure" in [s["signal"] for s in signals]

    def test_t_no_imbalance(self):
        quote = make_quote(bid_vol_1=1000, bid_vol_2=1000, bid_vol_3=1000,
                           bid_vol_4=1000, bid_vol_5=1000,
                           ask_vol_1=1000, ask_vol_2=1000, ask_vol_3=1000,
                           ask_vol_4=1000, ask_vol_5=1000)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_bid_support" not in sigs
        assert "t_ask_pressure" not in sigs

    def test_t_big_bid(self):
        hist = make_history(count=100, start_vol=0, step_vol=100)
        # avg_min_vol ~ 100 * 60 / 3 = 2000; big_order_multiplier=10 -> threshold 20000
        quote = make_quote(bid_vol_1=30000)
        signals = self.checker.check(quote, hist)
        assert "t_big_bid" in [s["signal"] for s in signals]

    def test_t_big_ask(self):
        hist = make_history(count=100, start_vol=0, step_vol=100)
        quote = make_quote(ask_vol_1=30000)
        signals = self.checker.check(quote, hist)
        assert "t_big_ask" in [s["signal"] for s in signals]

    # ━━━ 内外盘/资金流向 ━━━

    def test_t_flow_in(self):
        quote = make_quote(outer_vol=50000, inner_vol=30000)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_flow_in" in [s["signal"] for s in signals]

    def test_t_flow_out(self):
        quote = make_quote(outer_vol=30000, inner_vol=50000)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_flow_out" in [s["signal"] for s in signals]

    def test_t_flow_divergence_buy_sell_contradiction(self):
        quote = make_quote(outer_vol=50000, inner_vol=30000,
                           bid_vol_1=100, bid_vol_2=100, bid_vol_3=100,
                           bid_vol_4=100, bid_vol_5=100,
                           ask_vol_1=5000, ask_vol_2=5000, ask_vol_3=5000,
                           ask_vol_4=5000, ask_vol_5=5000)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        # outer > inner (buy volume), but 委比 is negative (sell orders pile up)
        assert "t_flow_divergence" in [s["signal"] for s in signals]

    def test_t_flow_divergence_sell_buy_contradiction(self):
        quote = make_quote(outer_vol=30000, inner_vol=50000,
                           bid_vol_1=5000, bid_vol_2=5000, bid_vol_3=5000,
                           bid_vol_4=5000, bid_vol_5=5000,
                           ask_vol_1=100, ask_vol_2=100, ask_vol_3=100,
                           ask_vol_4=100, ask_vol_5=100)
        hist = make_history()
        signals = self.checker.check(quote, hist)
        assert "t_flow_divergence" in [s["signal"] for s in signals]

    # ━━━ 已有信号的量比增强 ━━━

    def test_t_long_dip_with_vr_filter_passes(self):
        hist = make_history()
        quote = make_quote(price=195.0, prev_close=206.0, low=190.0,
                           volume_ratio=1.5)
        self.checker._day_low_pct["603929"] = -4.0
        self.checker._day_low["603929"] = 190.0
        signals = self.checker.check(quote, hist)
        assert "t_long_dip" in [s["signal"] for s in signals]

    def test_t_long_dip_with_vr_filter_blocked(self):
        hist = make_history()
        quote = make_quote(price=195.0, prev_close=206.0, low=190.0,
                           volume_ratio=0.5)
        self.checker._day_low_pct["603929"] = -4.0
        self.checker._day_low["603929"] = 190.0
        signals = self.checker.check(quote, hist)
        sigs = [s["signal"] for s in signals]
        assert "t_long_dip" not in sigs

    # ━━━ 大盘过滤 ━━━

    def test_market_drop_filter_long_signals(self):
        self.checker.set_market_context({"price": 3000.0})
        # Simulate old price for 5-min change calculation
        self.checker._index_history = [
            {"ts": 0, "price": 3050.0},
            {"ts": 99999999, "price": 3000.0},
        ]
        hist = make_history()
        quote = make_quote(price=195.0, avg_price=200.0, low=190.0)
        signals = self.checker.check(quote, hist)
        for s in signals:
            if s["signal"] in ("t_long_vwap_dip",):
                assert s["level"] == "low"
                assert s["msg"].startswith("⚠️大盘急跌中")

    def test_market_surge_filter_short_signals(self):
        self.checker.set_market_context({"price": 3100.0})
        self.checker._index_history = [
            {"ts": 0, "price": 3050.0},
            {"ts": 99999999, "price": 3100.0},
        ]
        hist = make_history()
        quote = make_quote(price=208.0, avg_price=200.0, high=215.0)
        signals = self.checker.check(quote, hist)
        for s in signals:
            if s["signal"] in ("t_short_vwap_surge",):
                assert s["level"] == "low"
                assert s["msg"].startswith("⚠️大盘急涨中")

    # ━━━ 已有的正T/反T信号仍正常工作 ━━━

    def test_existing_t_long_dip(self):
        hist = make_history()
        quote = make_quote(price=195.0, prev_close=206.0, low=190.0,
                           volume_ratio=1.5)
        self.checker._day_low_pct["603929"] = -5.0
        self.checker._day_low["603929"] = 190.0
        signals = self.checker.check(quote, hist)
        assert "t_long_dip" in [s["signal"] for s in signals]

    def test_existing_t_short_surge(self):
        hist = make_history()
        quote = make_quote(price=210.0, prev_close=206.0, high=220.0,
                           volume_ratio=2.0)
        self.checker._day_high_pct["603929"] = 7.0
        self.checker._day_high["603929"] = 220.0
        signals = self.checker.check(quote, hist)
        assert "t_short_surge" in [s["signal"] for s in signals]
