#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import time
import urllib.request

logger = logging.getLogger(__name__)


class IndexFetcher:
    def __init__(self, config: dict):
        index_cfg = config.get("index", {})
        self.code = index_cfg.get("code", "000001")
        self.exchange = index_cfg.get("exchange", "sh")
        self.name = index_cfg.get("name", "上证指数")
        self.api_timeout = config.get("monitor", {}).get("api_timeout", 5)
        self._risk_flag: bool = False

    def fetch(self) -> dict | None:
        url = f"http://qt.gtimg.cn/q={self.exchange}{self.code}"
        last_error = None
        for attempt in range(3):
            try:
                resp = urllib.request.urlopen(url, timeout=self.api_timeout)
                text = resp.read().decode("gbk")
                parts = text.strip().split("~")
                if len(parts) < 35:
                    logger.warning("指数响应字段不足: %s", self.code)
                    return None
                quote = {
                    "code": self.code,
                    "name": parts[1],
                    "price": float(parts[3]),
                    "prev_close": float(parts[4]),
                    "open": float(parts[5]),
                    "high": float(parts[33]) if parts[33] else 0.0,
                    "low": float(parts[34]) if parts[34] else 0.0,
                    "change_amount": float(parts[31]) if parts[31] else 0.0,
                    "change_pct": float(parts[32]) if parts[32] else 0.0,
                }
                chg = quote["change_pct"]
                if chg > 2.0 or chg < -2.0:
                    self._risk_flag = True
                else:
                    self._risk_flag = False
                return quote
            except Exception as e:
                last_error = e
                if attempt < 2:
                    time.sleep(1)
        logger.warning("获取指数行情失败 %s: %s", self.code, last_error)
        return None

    @property
    def risk_flag(self) -> bool:
        return self._risk_flag
