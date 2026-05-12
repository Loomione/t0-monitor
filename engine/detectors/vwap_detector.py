import datetime
import logging

logger = logging.getLogger(__name__)


class VWAPDetector:
    def __init__(self, config: dict, cooldown):
        s_cfg = config.get("signals", {})
        vwap_cfg = config.get("vwap", {})
        self.cooldown = cooldown
        self.vwap_dip_pct = s_cfg.get("vwap_dip_pct", -1.8)
        self.vwap_surge_pct = s_cfg.get("vwap_surge_pct", 1.8)
        self.opening_filter_minutes = vwap_cfg.get("opening_filter_minutes", 0)
        self._prev_above_vwap: dict[str, bool] = {}

    def detect(self, quote: dict, history: list[dict]) -> list[dict]:
        signals = []
        code = quote["code"]
        name = quote["name"]
        price = quote["price"]
        avg_price = quote.get("avg_price", 0)
        high = quote.get("high", 0)
        low = quote.get("low", 0)
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        now = datetime.datetime.now()

        if avg_price <= 0:
            return signals

        if self.opening_filter_minutes > 0:
            opening_start = now.replace(hour=9, minute=30, second=0, microsecond=0)
            opening_end = opening_start + datetime.timedelta(minutes=self.opening_filter_minutes)
            if now.time() < opening_end.time():
                return signals

        vwap_dev = (price - avg_price) / avg_price * 100

        if vwap_dev < self.vwap_dip_pct and price > low * 1.005:
            sk = f"{code}:t_long_vwap_dip"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_long_vwap_dip", "level": "medium",
                    "price": price,
                    "msg": (
                        f"正T：低于均价{vwap_dev:.1f}%，"
                        f"现价{price}，VWAP{avg_price}"
                    ),
                })
                self.cooldown.record_fire(sk, price)

        if vwap_dev > self.vwap_surge_pct and price < high * 0.995:
            sk = f"{code}:t_short_vwap_surge"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_short_vwap_surge", "level": "medium",
                    "price": price,
                    "msg": (
                        f"反T：高于均价{vwap_dev:.1f}%，"
                        f"现价{price}，VWAP{avg_price}"
                    ),
                })
                self.cooldown.record_fire(sk, price)

        prev_above = self._prev_above_vwap.get(code, None)
        currently_above = price >= avg_price
        if prev_above is not None and prev_above is False and currently_above:
            sk = f"{code}:t_vwap_break_up"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_vwap_break_up", "level": "medium",
                    "price": price,
                    "msg": f"突破均价线 VWAP={avg_price}，日内转强",
                })
                self.cooldown.record_fire(sk, price)

        if prev_above is not None and prev_above is True and not currently_above:
            sk = f"{code}:t_vwap_break_down"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_vwap_break_down", "level": "medium",
                    "price": price,
                    "msg": f"跌破均价线 VWAP={avg_price}，日内转弱",
                })
                self.cooldown.record_fire(sk, price)

        self._prev_above_vwap[code] = currently_above
        return signals
