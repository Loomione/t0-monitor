from unittest.mock import MagicMock

from engine.price_levels import PriceLevelChecker


def make_quote(code="603929", name="亚翔集成", price=200.0):
    return {
        "code": code, "name": name, "price": price,
        "prev_close": 206.0, "open": 202.22, "high": 206.66,
        "low": 198.01, "volume": 39610,
        "change_pct": -2.44, "change_amount": -5.03,
    }


class TestPriceLevelChecker:
    def setup_method(self):
        self.cooldown = MagicMock()
        self.cooldown.can_fire.return_value = True
        self.stocks_config = [
            {
                "code": "603929",
                "name": "亚翔集成",
                "key_levels": {
                    "add": 195,
                    "stop_loss": 170,
                    "take_profit": [240, 270, 300],
                },
            }
        ]
        self.checker = PriceLevelChecker(self.stocks_config, self.cooldown)

    def test_add_zone_trigger(self):
        signals = self.checker.check(make_quote(price=194.0))
        assert len(signals) == 1
        assert signals[0]["signal"] == "add_zone"
        assert signals[0]["level"] == "high"

    def test_stop_loss_trigger(self):
        signals = self.checker.check(make_quote(price=169.0))
        sig_names = [s["signal"] for s in signals]
        assert "stop_loss" in sig_names
        sl = [s for s in signals if s["signal"] == "stop_loss"][0]
        assert sl["level"] == "critical"

    def test_take_profit_multi(self):
        signals = self.checker.check(make_quote(price=280.0))
        sig_names = [s["signal"] for s in signals]
        assert "take_profit_1" in sig_names
        assert "take_profit_2" in sig_names
        assert "take_profit_3" not in sig_names

    def test_cooldown_dedup(self):
        self.cooldown.can_fire.return_value = False
        signals = self.checker.check(make_quote(price=194.0))
        assert len(signals) == 0
