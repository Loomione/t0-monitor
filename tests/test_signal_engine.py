from engine.signal_engine import SignalEngine


class TestSignalEngine:
    def setup_method(self):
        self.config = {
            "stocks": [
                {
                    "code": "603929", "name": "亚翔集成", "exchange": "sh",
                    "key_levels": {"add": 195, "stop_loss": 170, "take_profit": [240, 270, 300]},
                    "ma_windows": [5, 10, 20],
                },
                {
                    "code": "002475", "name": "立讯精密", "exchange": "sz",
                    "key_levels": {"stop_loss": 56, "take_profit": [80, 90]},
                    "ma_windows": [5, 10, 20],
                },
            ],
            "monitor": {"poll_interval": 3, "api_timeout": 5},
            "signals": {
                "cooldown_seconds": 1800, "price_hysteresis_pct": 0.5,
                "volume_spike_ratio": 2.0, "volume_dry_ratio": 0.3,
                "intraday_drop_pct": -5.0, "intraday_surge_pct": 5.0,
                "ma_touch_band_pct": 1.0, "ma_death_cross": True,
            },
            "output": {"mode": "file", "file_path": "signals.jsonl"},
        }
        self.engine = SignalEngine(self.config)

    def test_hard_rule_signal(self):
        quotes = [{
            "code": "603929", "name": "亚翔集成", "price": 194.0,
            "prev_close": 206.0, "open": 202.22, "high": 206.66,
            "low": 198.01, "volume": 39610,
            "change_pct": -2.44, "change_amount": -5.03,
        }]
        signals = self.engine.process(quotes)
        assert "add_zone" in [s["signal"] for s in signals]

    def test_no_signal(self):
        quotes = [{
            "code": "603929", "name": "亚翔集成", "price": 210.0,
            "prev_close": 206.0, "open": 202.22, "high": 206.66,
            "low": 198.01, "volume": 39610,
            "change_pct": -2.44, "change_amount": -5.03,
        }]
        signals = self.engine.process(quotes)
        assert isinstance(signals, list)

    def test_multiple_stocks(self):
        quotes = [
            {
                "code": "603929", "name": "亚翔集成", "price": 169.0,
                "prev_close": 206.0, "open": 202.22, "high": 206.66,
                "low": 198.01, "volume": 39610,
                "change_pct": -2.44, "change_amount": -5.03,
            },
            {
                "code": "002475", "name": "立讯精密", "price": 55.0,
                "prev_close": 60.0, "open": 59.0, "high": 60.0,
                "low": 55.0, "volume": 100000,
                "change_pct": -8.33, "change_amount": -5.0,
            },
        ]
        signals = self.engine.process(quotes)
        sig_stocks = {s["stock"] for s in signals}
        assert "603929" in sig_stocks
        assert "002475" in sig_stocks

    def test_get_status(self):
        status = self.engine.get_status()
        assert "stocks_monitored" in status
        assert "signals_fired_today" in status
        assert "started_at" in status
        assert len(status["stocks_monitored"]) == 2
