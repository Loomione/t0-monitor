import datetime
import logging

logger = logging.getLogger(__name__)


class VolumeDetector:
    def __init__(self, config: dict, cooldown):
        s_cfg = config.get("signals", {})
        self.cooldown = cooldown
        self.vol_dry_stop_drop = s_cfg.get("vol_dry_stop_drop", -1.5)
        self.vol_dry_stop_vr = s_cfg.get("vol_dry_stop_vr", 0.8)
        self.vol_surge_confirm_rise = s_cfg.get("vol_surge_confirm_rise", 0.5)
        self.vol_surge_confirm_vr = s_cfg.get("vol_surge_confirm_vr", 2.0)

    def detect(self, quote: dict, history: list[dict]) -> list[dict]:
        signals = []
        code = quote["code"]
        name = quote["name"]
        price = quote["price"]
        volume_ratio = quote.get("volume_ratio", 0)
        prev_close = quote.get("prev_close", 0)
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if prev_close <= 0:
            return signals

        intraday = (price - prev_close) / prev_close * 100

        if intraday <= self.vol_dry_stop_drop and volume_ratio < self.vol_dry_stop_vr and volume_ratio > 0:
            sk = f"{code}:t_volume_dry_stop"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_volume_dry_stop", "level": "medium",
                    "price": price,
                    "msg": f"缩量止跌 量比={volume_ratio}，可考虑接回",
                })
                self.cooldown.record_fire(sk, price)

        if intraday >= self.vol_surge_confirm_rise and volume_ratio >= self.vol_surge_confirm_vr:
            sk = f"{code}:t_volume_surge_confirm"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_volume_surge_confirm", "level": "medium",
                    "price": price,
                    "msg": f"放量上攻 量比={volume_ratio}，反弹有效",
                })
                self.cooldown.record_fire(sk, price)

        return signals
