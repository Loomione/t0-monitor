import datetime
import logging

logger = logging.getLogger(__name__)


class OrderBookDetector:
    def __init__(self, config: dict, cooldown):
        s_cfg = config.get("signals", {})
        self.cooldown = cooldown
        self.bid_ask_imbalance = s_cfg.get("bid_ask_imbalance", 1.8)
        self.big_order_multiplier = s_cfg.get("big_order_multiplier", 10)

    def detect(self, quote: dict, history: list[dict]) -> list[dict]:
        signals = []
        code = quote["code"]
        name = quote["name"]
        price = quote["price"]
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        bid_vols = [quote.get(f"bid_vol_{i}", 0) for i in range(1, 6)]
        ask_vols = [quote.get(f"ask_vol_{i}", 0) for i in range(1, 6)]
        bid_total = sum(bid_vols)
        ask_total = sum(ask_vols)

        if bid_total > ask_total * self.bid_ask_imbalance and ask_total > 0:
            ratio = bid_total / ask_total
            sk = f"{code}:t_bid_support"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_bid_support", "level": "medium",
                    "price": price,
                    "msg": f"买盘堆积 买卖比={ratio:.2f}，下方托底",
                })
                self.cooldown.record_fire(sk, price)

        if ask_total > bid_total * self.bid_ask_imbalance and bid_total > 0:
            ratio = bid_total / ask_total
            sk = f"{code}:t_ask_pressure"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_ask_pressure", "level": "medium",
                    "price": price,
                    "msg": f"卖盘堆积 买卖比={ratio:.2f}，上方压制",
                })
                self.cooldown.record_fire(sk, price)

        avg_min_vol = self._calc_avg_min_volume(history)
        bid1_vol = quote.get("bid_vol_1", 0)
        if bid1_vol > avg_min_vol * self.big_order_multiplier and avg_min_vol > 0:
            sk = f"{code}:t_big_bid"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_big_bid", "level": "medium",
                    "price": price,
                    "msg": f"大买单托底 买一{bid1_vol}手",
                })
                self.cooldown.record_fire(sk, price)

        ask1_vol = quote.get("ask_vol_1", 0)
        if ask1_vol > avg_min_vol * self.big_order_multiplier and avg_min_vol > 0:
            sk = f"{code}:t_big_ask"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_big_ask", "level": "medium",
                    "price": price,
                    "msg": f"大卖单压顶 卖一{ask1_vol}手",
                })
                self.cooldown.record_fire(sk, price)

        return signals

    def _calc_avg_min_volume(self, history: list[dict]) -> float:
        window = history[-20:] if len(history) >= 20 else history
        if len(window) < 2:
            return 0
        vol_diff = window[-1].get("volume", 0) - window[0].get("volume", 0)
        if vol_diff <= 0:
            return 0
        seconds = len(window) * 3
        return vol_diff / seconds * 60
