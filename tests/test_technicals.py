from unittest.mock import MagicMock

from engine.technicals import TechnicalChecker


def make_history(prices, volumes=None):
    hist = []
    for i, p in enumerate(prices):
        vol = volumes[i] if volumes else 10000
        hist.append({"ts": f"2026-05-14 09:{30 + i % 60:02d}:00", "price": p, "volume": vol})
    return hist


def make_quote(price=200.0, volume=50000, prev_close=206.0):
    return {
        "code": "603929", "name": "亚翔集成", "price": price,
        "prev_close": prev_close, "open": prev_close,
        "high": price + 5, "low": price - 5,
        "volume": volume,
        "change_pct": (price - prev_close) / prev_close * 100,
        "change_amount": price - prev_close,
    }


class TestTechnicalChecker:
    def setup_method(self):
        self.cooldown = MagicMock()
        self.cooldown.can_fire.return_value = True
        self.config = {
            "signals": {
                "volume_spike_ratio": 2.0,
                "volume_dry_ratio": 0.3,
                "intraday_drop_pct": -5.0,
                "intraday_surge_pct": 5.0,
                "ma_touch_band_pct": 1.0,
                "ma_death_cross": True,
            },
            "stocks": [
                {"code": "603929", "name": "亚翔集成", "ma_windows": [5, 10, 20]},
            ],
        }
        self.checker = TechnicalChecker(self.config, self.cooldown)

    def test_volume_spike(self):
        hist = make_history([200.0] * 20, volumes=[1000] * 20)
        quote = make_quote(volume=50000)
        signals = self.checker.check(quote, hist)
        assert "volume_spike" in [s["signal"] for s in signals]

    def test_volume_dry(self):
        hist = make_history([200.0] * 20, volumes=[10000] * 20)
        quote = make_quote(volume=100)
        signals = self.checker.check(quote, hist)
        assert "volume_dry" in [s["signal"] for s in signals]

    def test_intraday_drop(self):
        hist = make_history([210.0] * 20)
        quote = make_quote(price=190.0, prev_close=200.0)
        signals = self.checker.check(quote, hist)
        assert "intraday_drop" in [s["signal"] for s in signals]

    def test_intraday_surge(self):
        hist = make_history([200.0] * 20)
        quote = make_quote(price=215.0, prev_close=200.0)
        signals = self.checker.check(quote, hist)
        assert "intraday_surge" in [s["signal"] for s in signals]

    def test_ma_death_cross(self):
        prices = [100 + i for i in range(20)] + [50]
        hist = make_history(prices)
        quote = make_quote(price=50, prev_close=52)
        signals = self.checker.check(quote, hist)
        sig_names = [s["signal"] for s in signals]
        assert "ma_death_cross" in sig_names

    def test_data_insufficient(self):
        hist = make_history([200.0] * 5)
        quote = make_quote(price=210.0, prev_close=200.0)
        signals = self.checker.check(quote, hist)
        assert len(signals) > 0
        for s in signals:
            assert s.get("data_insufficient") is True
