#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""做T模式识别器 — 检测日内正T/反T机会"""

import datetime
import logging
import time

from engine.detectors.vwap_detector import VWAPDetector
from engine.detectors.volume_detector import VolumeDetector
from engine.detectors.orderbook_detector import OrderBookDetector
from engine.detectors.flow_detector import FlowDetector

logger = logging.getLogger(__name__)

LONG_SIGNALS = {
    "t_long_dip", "t_long_gap_fill",
    "t_long_vwap_dip", "t_vwap_break_up",
    "t_volume_dry_stop", "t_volume_surge_confirm",
    "t_bid_support", "t_big_bid", "t_flow_in",
}

SHORT_SIGNALS = {
    "t_short_surge", "t_short_gap_fade", "t_short_tail",
    "t_short_vwap_surge", "t_vwap_break_down",
    "t_ask_pressure", "t_big_ask", "t_flow_out",
}


class TPatternChecker:
    """识别正T（先买后卖）和反T（先卖后买）的日内信号"""

    def __init__(self, config: dict, cooldown):
        t_cfg = config.get("t_patterns", {})
        s_cfg = config.get("signals", {})
        self.enabled = t_cfg.get("enabled", True)
        self.cooldown = cooldown

        # 正T 阈值
        self.dip_pct = t_cfg.get("dip_pct", -3.0)
        self.bounce_pct = t_cfg.get("bounce_pct", 1.5)
        self.gap_down_pct = t_cfg.get("gap_down_pct", -2.0)

        # 反T 阈值
        self.surge_pct = t_cfg.get("surge_pct", 6.0)
        self.fade_pct = t_cfg.get("fade_pct", -2.0)
        self.gap_up_pct = t_cfg.get("gap_up_pct", 3.0)
        self.tail_surge_pct = t_cfg.get("tail_surge_pct", 3.0)

        # 通用
        self.gap_fill_band_pct = t_cfg.get("gap_fill_band_pct", 0.3)

        # 尾盘时间
        tail_str = t_cfg.get("tail_time", "14:30")
        h, m = tail_str.split(":")
        self.tail_time = datetime.time(int(h), int(m))

        # VWAP 信号参数
        self.vwap_dip_pct = s_cfg.get("vwap_dip_pct", -1.8)
        self.vwap_surge_pct = s_cfg.get("vwap_surge_pct", 1.8)

        # 盘口信号参数
        self.bid_ask_imbalance = s_cfg.get("bid_ask_imbalance", 1.8)
        self.big_order_multiplier = s_cfg.get("big_order_multiplier", 10)

        # 资金流向参数
        self.flow_in_ratio = s_cfg.get("flow_in_ratio", 1.3)
        self.flow_out_ratio = s_cfg.get("flow_out_ratio", 1.3)
        self.bid_ask_diff_pct = s_cfg.get("bid_ask_diff_pct", 30.0)

        # 量比信号参数
        self.vol_dry_stop_drop = s_cfg.get("vol_dry_stop_drop", -1.5)
        self.vol_dry_stop_vr = s_cfg.get("vol_dry_stop_vr", 0.8)
        self.vol_surge_confirm_rise = s_cfg.get("vol_surge_confirm_rise", 0.5)
        self.vol_surge_confirm_vr = s_cfg.get("vol_surge_confirm_vr", 2.0)

        # 大盘过滤参数
        self.market_drop_filter = s_cfg.get("market_drop_filter", -0.5)
        self.market_surge_filter = s_cfg.get("market_surge_filter", 0.8)

        # 量比过滤（增强已有信号）
        self.dip_bounce_min_vr = s_cfg.get("dip_bounce_min_vr", 0.8)
        self.surge_fade_min_vr = s_cfg.get("surge_fade_min_vr", 1.0)

        # 记录日内极值
        self._day_low: dict[str, float] = {}
        self._day_high: dict[str, float] = {}
        self._day_low_pct: dict[str, float] = {}
        self._day_high_pct: dict[str, float] = {}

        # VWAP break 追踪
        self._prev_above_vwap: dict[str, bool] = {}

        # 子检测器
        self._vwap_detector = VWAPDetector(config, cooldown)
        self._volume_detector = VolumeDetector(config, cooldown)
        self._orderbook_detector = OrderBookDetector(config, cooldown)
        self._flow_detector = FlowDetector(config, cooldown)
        self._prev_above_vwap = self._vwap_detector._prev_above_vwap

        # 大盘上下文
        self._market_ctx: dict | None = None
        self._index_history: list[dict] = []

    def _intraday_pct(self, price: float, prev_close: float) -> float:
        if prev_close <= 0:
            return 0
        return (price - prev_close) / prev_close * 100

    def _gap_pct(self, open_price: float, prev_close: float) -> float:
        if prev_close <= 0:
            return 0
        return (open_price - prev_close) / prev_close * 100

    def _calc_avg_min_volume(self, history: list[dict]) -> float:
        window = history[-20:] if len(history) >= 20 else history
        if len(window) < 2:
            return 0
        vol_diff = window[-1].get("volume", 0) - window[0].get("volume", 0)
        if vol_diff <= 0:
            return 0
        seconds = len(window) * 3
        return vol_diff / seconds * 60

    def _calc_weibi(self, quote: dict) -> float:
        bid_total = sum(quote.get(f"bid_vol_{i}", 0) for i in range(1, 6))
        ask_total = sum(quote.get(f"ask_vol_{i}", 0) for i in range(1, 6))
        total = bid_total + ask_total
        if total == 0:
            return 0.0
        return (bid_total - ask_total) / total * 100

    def set_market_context(self, index_quote: dict | None):
        self._market_ctx = index_quote
        if index_quote:
            self._index_history.append({
                "ts": time.time(),
                "price": index_quote["price"],
            })
            if len(self._index_history) > 300:
                self._index_history = self._index_history[-300:]

    def _market_5min_change(self) -> float:
        if len(self._index_history) < 2:
            return 0.0
        now = self._index_history[-1]["ts"]
        cutoff = now - 300
        old_price = None
        for entry in self._index_history:
            if entry["ts"] <= cutoff:
                old_price = entry["price"]
            else:
                break
        if old_price is None or old_price <= 0:
            return 0.0
        curr = self._index_history[-1]["price"]
        return (curr - old_price) / old_price * 100

    def check(self, quote: dict, history: list[dict]) -> list[dict]:
        if not self.enabled:
            return []

        signals = []
        code = quote["code"]
        name = quote["name"]
        price = quote["price"]
        prev_close = quote.get("prev_close", 0)
        open_price = quote.get("open", 0)
        high = quote.get("high", 0)
        low = quote.get("low", 0)
        avg_price = quote.get("avg_price", 0)
        volume_ratio = quote.get("volume_ratio", 0)
        outer_vol = quote.get("outer_vol", 0)
        inner_vol = quote.get("inner_vol", 0)
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        now = datetime.datetime.now()

        if prev_close <= 0:
            return signals

        intraday = self._intraday_pct(price, prev_close)
        gap = self._gap_pct(open_price, prev_close)

        intraday_at_low = self._intraday_pct(low, prev_close)
        intraday_at_high = self._intraday_pct(high, prev_close)

        if code not in self._day_low or intraday_at_low < self._day_low_pct.get(code, 0):
            self._day_low[code] = low
            self._day_low_pct[code] = intraday_at_low
        if code not in self._day_high or intraday_at_high > self._day_high_pct.get(code, 0):
            self._day_high[code] = high
            self._day_high_pct[code] = intraday_at_high

        # ━━━ 大盘过滤状态 ━━━
        market_5min = self._market_5min_change()
        market_drop_warn = market_5min < self.market_drop_filter
        market_surge_warn = market_5min > self.market_surge_filter

        # ━━━ 正T信号 ━━━

        low_pct = self._day_low_pct.get(code, 0)
        day_low = self._day_low.get(code, 0)
        if low_pct <= self.dip_pct and day_low > 0:
            vr = quote.get("volume_ratio", 0)
            if vr >= self.dip_bounce_min_vr:
                bounce_from_low = (price - day_low) / day_low * 100
                if bounce_from_low >= self.bounce_pct:
                    sk = f"{code}:t_long_dip"
                    if self.cooldown.can_fire(sk, price):
                        signals.append({
                            "ts": ts, "stock": code, "name": name,
                            "signal": "t_long_dip", "level": "medium",
                            "price": price,
                            "msg": (
                                f"🔵 做T正T {name} 急跌反弹 | "
                                f"日内跌至{low_pct:.1f}%→弹至{intraday:.1f}% "
                                f"| 现价{price} | 反弹{bounce_from_low:.1f}%"
                            ),
                        })
                        self.cooldown.record_fire(sk, price)

        if gap <= self.gap_down_pct:
            dist_from_prev = abs(price - prev_close) / prev_close * 100
            if dist_from_prev <= self.gap_fill_band_pct:
                sk = f"{code}:t_long_gap_fill"
                if self.cooldown.can_fire(sk, price):
                    signals.append({
                        "ts": ts, "stock": code, "name": name,
                        "signal": "t_long_gap_fill", "level": "medium",
                        "price": price,
                        "msg": (
                            f"🔵 做T正T {name} 低开缺口回补 | "
                            f"低开{gap:.1f}%→回补至{intraday:.1f}% "
                            f"| 现价{price}"
                        ),
                    })
                    self.cooldown.record_fire(sk, price)

        # ━━━ 反T信号 ━━━

        high_pct = self._day_high_pct.get(code, 0)
        day_high = self._day_high.get(code, 0)
        if high_pct >= self.surge_pct and day_high > 0:
            vr = quote.get("volume_ratio", 0)
            if vr >= self.surge_fade_min_vr:
                fade_from_high = (price - day_high) / day_high * 100
                if fade_from_high <= self.fade_pct:
                    sk = f"{code}:t_short_surge"
                    if self.cooldown.can_fire(sk, price):
                        signals.append({
                            "ts": ts, "stock": code, "name": name,
                            "signal": "t_short_surge", "level": "medium",
                            "price": price,
                            "msg": (
                                f"🔴 做T反T {name} 急拉回落 | "
                                f"日内涨至{high_pct:.1f}%→回落至{intraday:.1f}% "
                                f"| 现价{price} | 回落{abs(fade_from_high):.1f}%"
                            ),
                        })
                        self.cooldown.record_fire(sk, price)

        if gap >= self.gap_up_pct:
            dist_above_prev = (price - prev_close) / prev_close * 100
            if dist_above_prev <= 1.0:
                sk = f"{code}:t_short_gap_fade"
                if self.cooldown.can_fire(sk, price):
                    signals.append({
                        "ts": ts, "stock": code, "name": name,
                        "signal": "t_short_gap_fade", "level": "medium",
                        "price": price,
                        "msg": (
                            f"🔴 做T反T {name} 高开缺口回补 | "
                            f"高开{gap:.1f}%→回落至{intraday:.1f}% "
                            f"| 现价{price}"
                        ),
                    })
                    self.cooldown.record_fire(sk, price)

        if now.time() >= self.tail_time:
            if intraday >= self.tail_surge_pct:
                sk = f"{code}:t_short_tail"
                if self.cooldown.can_fire(sk, price):
                    signals.append({
                        "ts": ts, "stock": code, "name": name,
                        "signal": "t_short_tail", "level": "medium",
                        "price": price,
                        "msg": (
                            f"🔴 做T反T {name} 尾盘冲高 | "
                            f"现价{price} | 日内涨幅{intraday:.1f}% "
                            f"| ⚠️尾盘拉高次日易低开"
                        ),
                    })
                    self.cooldown.record_fire(sk, price)

        # ━━━ 子检测器信号（VWAP、量比、盘口、资金流向）━━━
        signals.extend(self._vwap_detector.detect(quote, history))
        signals.extend(self._volume_detector.detect(quote, history))
        signals.extend(self._orderbook_detector.detect(quote, history))
        signals.extend(self._flow_detector.detect(quote, history))

        # ━━━ 大盘过滤 后处理 ━━━
        for s in signals:
            sig = s["signal"]
            if sig in LONG_SIGNALS and market_drop_warn:
                s["level"] = "low"
                s["msg"] = "⚠️大盘急跌中 " + s["msg"]
            elif sig in SHORT_SIGNALS and market_surge_warn:
                s["level"] = "low"
                s["msg"] = "⚠️大盘急涨中 " + s["msg"]

        return signals
