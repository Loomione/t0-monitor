#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import time
import urllib.request
from datetime import datetime

logger = logging.getLogger(__name__)

DEFAULT_MAX_QUOTE_AGE_SECONDS = 10

FIELD_MAP = {
    7: "outer_vol",
    8: "inner_vol",
    9: "bid_price_1",
    10: "bid_vol_1",
    11: "bid_price_2",
    12: "bid_vol_2",
    13: "bid_price_3",
    14: "bid_vol_3",
    15: "bid_price_4",
    16: "bid_vol_4",
    17: "bid_price_5",
    18: "bid_vol_5",
    19: "ask_price_1",
    20: "ask_vol_1",
    21: "ask_price_2",
    22: "ask_vol_2",
    23: "ask_price_3",
    24: "ask_vol_3",
    25: "ask_price_4",
    26: "ask_vol_4",
    27: "ask_price_5",
    28: "ask_vol_5",
    35: "amount",
    38: "turnover_rate",
    43: "amplitude",
    49: "volume_ratio",
    50: "bid_ask_diff",
    51: "avg_price",
}


class QuoteFetcher:
    def __init__(self, config: dict):
        self.config = config
        self.stocks = config.get("stocks", [])
        self.api_timeout = config.get("monitor", {}).get("api_timeout", 5)

    def fetch(self, code: str, exchange: str) -> dict | None:
        url = f"http://qt.gtimg.cn/q={exchange}{code}"
        last_error = None
        for attempt in range(3):
            try:
                resp = urllib.request.urlopen(url, timeout=self.api_timeout)
                text = resp.read().decode("gbk")
                parts = text.strip().split("~")
                if len(parts) < 53:
                    logger.warning("响应字段不足: %s (共%d个)", code, len(parts))
                    return None
                quote = {
                    "code": code,
                    "name": parts[1],
                    "source": "tencent",
                    "fetched_at": datetime.now().isoformat(timespec="seconds"),
                    "price": float(parts[3]),
                    "prev_close": float(parts[4]),
                    "open": float(parts[5]),
                    "volume": int(parts[6]) if parts[6] else 0,
                    "change_amount": float(parts[31]) if parts[31] else 0.0,
                    "change_pct": float(parts[32]) if parts[32] else 0.0,
                    "high": float(parts[33]) if parts[33] else 0.0,
                    "low": float(parts[34]) if parts[34] else 0.0,
                }
                for idx, name in FIELD_MAP.items():
                    try:
                        val = parts[idx].strip()
                        if not val:
                            val = "0"
                        if idx in (7, 8):  # outer_vol, inner_vol
                            quote[name] = int(val)
                        elif idx in (9, 11, 13, 15, 17, 19, 21, 23, 25, 27):
                            quote[name] = float(val)
                        elif idx in (10, 12, 14, 16, 18, 20, 22, 24, 26, 28):
                            quote[name] = int(val)
                        elif idx == 50:  # bid_ask_diff
                            quote[name] = int(val)
                        else:
                            quote[name] = float(val)
                    except (ValueError, IndexError) as e:
                        logger.debug("解析字段 %d (%s) 失败: %s", idx, name, e)
                        quote[name] = 0
                return quote
            except Exception as e:
                last_error = e
                if attempt < 2:
                    time.sleep(1)
        logger.warning("获取行情失败 %s%s: %s", exchange, code, last_error)
        return None

    def fetch_all(self) -> list[dict]:
        results = []
        for stock in self.stocks:
            quote = self.fetch(stock["code"], stock["exchange"])
            if quote:
                results.append(quote)
        return results


def _quote_age_seconds(fetched_at, now: datetime) -> float | None:
    if fetched_at is None:
        return None
    if isinstance(fetched_at, datetime):
        return (now - fetched_at).total_seconds()
    if isinstance(fetched_at, (int, float)) and not isinstance(fetched_at, bool):
        return now.timestamp() - float(fetched_at)
    if isinstance(fetched_at, str):
        try:
            parsed = datetime.fromisoformat(fetched_at)
        except ValueError:
            return float("inf")
        if parsed.tzinfo is not None and now.tzinfo is None:
            return now.timestamp() - parsed.timestamp()
        return (now - parsed).total_seconds()
    return float("inf")


def validate_quote(quote: dict, config: dict | None = None, now: datetime | None = None) -> tuple[bool, str]:
    if not isinstance(quote, dict):
        return False, "quote must be a dict"
    if not quote.get("code") or not quote.get("name"):
        return False, "missing code or name"

    for key in ("price", "prev_close", "open", "high", "low"):
        value = quote.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
            return False, f"invalid {key}"

    price = float(quote["price"])
    open_price = float(quote["open"])
    high = float(quote["high"])
    low = float(quote["low"])
    if high < low:
        return False, "high below low"
    if high < max(price, open_price):
        return False, "high below traded price"
    if low > min(price, open_price):
        return False, "low above traded price"

    if now is None:
        now = datetime.now()
    monitor = (config or {}).get("monitor", {})
    max_age = monitor.get("max_quote_age_seconds", DEFAULT_MAX_QUOTE_AGE_SECONDS)
    age = _quote_age_seconds(quote.get("fetched_at"), now)
    if age is not None and age > max_age:
        return False, "stale quote"
    return True, "ok"


def filter_valid_quotes(quotes: list[dict], config: dict | None = None, now: datetime | None = None) -> list[dict]:
    valid_quotes = []
    for quote in quotes:
        is_valid, reason = validate_quote(quote, config=config, now=now)
        if is_valid:
            valid_quotes.append(quote)
        else:
            logger.warning("丢弃无效行情 %s: %s", quote.get("code") if isinstance(quote, dict) else "?", reason)
    return valid_quotes
