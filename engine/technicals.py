#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def _calc_ma(prices: list, window: int) -> Optional[float]:
    if len(prices) < window:
        return None
    return sum(prices[-window:]) / window


class TechnicalChecker:
    def __init__(self, config: dict, cooldown):
        self.config = config
        self.cooldown = cooldown
        signals_cfg = config.get("signals", {})
        self.volume_spike_ratio = signals_cfg.get("volume_spike_ratio", 2.0)
        self.volume_dry_ratio = signals_cfg.get("volume_dry_ratio", 0.3)
        self.intraday_drop_pct = signals_cfg.get("intraday_drop_pct", -5.0)
        self.intraday_surge_pct = signals_cfg.get("intraday_surge_pct", 5.0)
        self.ma_touch_band_pct = signals_cfg.get("ma_touch_band_pct", 1.0)
        self.ma_death_cross_enabled = signals_cfg.get("ma_death_cross", True)
        self.stocks_config = {s["code"]: s for s in config.get("stocks", [])}

    def check(self, quote: dict, history: list[dict]) -> list[dict]:
        signals = []
        code = quote["code"]
        name = quote["name"]
        price = quote["price"]
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        stock_cfg = self.stocks_config.get(code, {})
        ma_windows = stock_cfg.get("ma_windows", [5, 10, 20])
        prices = [h["price"] for h in history]
        data_insufficient = len(prices) < 20

        if quote.get("prev_close", 0) > 0:
            intraday_pct = (price - quote["prev_close"]) / quote["prev_close"] * 100
        else:
            intraday_pct = 0

        sk = f"{code}:intraday_drop"
        if intraday_pct <= self.intraday_drop_pct and self.cooldown.can_fire(sk, price):
            signals.append({
                "ts": ts, "stock": code, "name": name,
                "signal": "intraday_drop", "level": "high",
                "price": price,
                "msg": f"{name} 现价{price} 日内急跌{intraday_pct:.2f}%",
                "data_insufficient": data_insufficient,
            })
            self.cooldown.record_fire(sk, price)

        sk = f"{code}:intraday_surge"
        if intraday_pct >= self.intraday_surge_pct and self.cooldown.can_fire(sk, price):
            signals.append({
                "ts": ts, "stock": code, "name": name,
                "signal": "intraday_surge", "level": "medium",
                "price": price,
                "msg": f"{name} 现价{price} 日内急拉{intraday_pct:.2f}%",
                "data_insufficient": data_insufficient,
            })
            self.cooldown.record_fire(sk, price)

        if data_insufficient:
            return signals

        total_vol = sum(h.get("volume", 0) for h in history)
        avg_volume = total_vol / len(history) if history else 0
        vol_ratio = quote.get("volume", 0) / avg_volume if avg_volume > 0 else 0

        mas = {}
        for w in ma_windows:
            ma = _calc_ma(prices, w)
            if ma is not None:
                mas[w] = ma

        sk = f"{code}:volume_spike"
        if vol_ratio > self.volume_spike_ratio and self.cooldown.can_fire(sk, price):
            signals.append({
                "ts": ts, "stock": code, "name": name,
                "signal": "volume_spike", "level": "medium",
                "price": price,
                "msg": f"{name} 现价{price} 放量异动(量比{vol_ratio:.2f})",
            })
            self.cooldown.record_fire(sk, price)

        sk = f"{code}:volume_dry"
        if 0 < vol_ratio < self.volume_dry_ratio and self.cooldown.can_fire(sk, price):
            signals.append({
                "ts": ts, "stock": code, "name": name,
                "signal": "volume_dry", "level": "low",
                "price": price,
                "msg": f"{name} 现价{price} 缩量极致(量比{vol_ratio:.2f})",
            })
            self.cooldown.record_fire(sk, price)

        for w, ma in mas.items():
            if ma == 0:
                continue
            sk = f"{code}:ma_touch_ma{w}"
            dist_pct = abs(price - ma) / ma * 100
            if dist_pct <= self.ma_touch_band_pct and self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": f"ma_touch_ma{w}", "level": "low",
                    "price": price,
                    "msg": f"{name} 现价{price} 触及MA{w}({ma:.2f})",
                })
                self.cooldown.record_fire(sk, price)

        if self.ma_death_cross_enabled and len(prices) >= 11:
            ma5_now = _calc_ma(prices, 5)
            ma10_now = _calc_ma(prices, 10)
            ma5_prev = _calc_ma(prices[:-1], 5)
            ma10_prev = _calc_ma(prices[:-1], 10)
            if all(v is not None for v in [ma5_now, ma10_now, ma5_prev, ma10_prev]):
                if ma5_prev >= ma10_prev and ma5_now < ma10_now:
                    sk = f"{code}:ma_death_cross"
                    if self.cooldown.can_fire(sk, price):
                        signals.append({
                            "ts": ts, "stock": code, "name": name,
                            "signal": "ma_death_cross", "level": "medium",
                            "price": price,
                            "msg": f"{name} MA5下穿MA10({ma5_now:.2f}<{ma10_now:.2f})",
                        })
                        self.cooldown.record_fire(sk, price)

        return signals
