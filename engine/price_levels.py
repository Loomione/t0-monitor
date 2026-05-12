#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import logging

from utils.edge_trigger import EdgeTrigger

logger = logging.getLogger(__name__)

LEVEL_MAP = {
    "stop_loss": "critical",
    "add_zone": "high",
    "take_profit_1": "high",
    "take_profit_2": "medium",
    "take_profit_3": "low",
}


class PriceLevelChecker:
    def __init__(self, stocks_config: list, cooldown):
        self.stocks_config = {s["code"]: s for s in stocks_config}
        self.cooldown = cooldown
        self.edge_trigger = EdgeTrigger()

    def check(self, quote: dict) -> list[dict]:
        signals = []
        stock = self.stocks_config.get(quote["code"])
        if stock is None:
            return signals

        levels = stock.get("key_levels", {})
        price = quote["price"]
        name = quote["name"]
        code = quote["code"]
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        checks = []
        if "add" in levels:
            checks.append(("add_zone", price <= levels["add"], levels["add"]))
        if "stop_loss" in levels:
            checks.append(("stop_loss", price <= levels["stop_loss"], levels["stop_loss"]))
        tp_list = levels.get("take_profit", [])
        for i, tp in enumerate(tp_list):
            checks.append((f"take_profit_{i + 1}", price >= tp, tp))

        for sig_name, triggered, level_price in checks:
            signal_key = f"{code}:{sig_name}"
            if sig_name == "stop_loss":
                if not triggered:
                    continue
            else:
                if not self.edge_trigger.should_fire(signal_key, triggered):
                    continue
            if not self.cooldown.can_fire(signal_key, price):
                continue

            level = LEVEL_MAP.get(sig_name, "low")
            if sig_name == "add_zone":
                msg = f"{name} 现价{price} 进入加仓区(≤{level_price})"
            elif sig_name == "stop_loss":
                msg = f"{name} 现价{price} 触发止损(≤{level_price})"
            elif sig_name.startswith("take_profit"):
                idx = sig_name.split("_")[-1]
                msg = f"{name} 现价{price} 触发止盈{idx}(≥{level_price})"
            else:
                msg = f"{name} 现价{price} 触发{sig_name}({level_price})"

            signals.append({
                "ts": ts,
                "stock": code,
                "name": name,
                "signal": sig_name,
                "level": level,
                "price": price,
                "msg": msg,
            })
            self.cooldown.record_fire(signal_key, price)

        return signals
