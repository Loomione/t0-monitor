#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import logging

from data.index_fetcher import IndexFetcher
from data.quote_fetcher import QuoteFetcher
from engine.price_levels import PriceLevelChecker
from engine.technicals import TechnicalChecker
from engine.t_patterns import TPatternChecker
from engine.detectors.market_context import MarketContext
from engine.scoring.signal_scorer import SignalScorer
from engine.merging.signal_merger import SignalMerger
from engine.merging.signal_gate import SignalGate
from utils.cooldown import DynamicCooldown

logger = logging.getLogger(__name__)

BLACKLIST_SIGNALS = {
    "ma_death_cross",
    "intraday_surge", "intraday_drop",
    "volume_spike", "volume_dry",
}


class SignalEngine:
    def __init__(self, config: dict):
        self.config = config
        signals_cfg = config.get("signals", {})
        self.cooldown = DynamicCooldown(config)
        self.fetcher = QuoteFetcher(config)
        self.index_fetcher = IndexFetcher(config)
        self.price_checker = PriceLevelChecker(
            config.get("stocks", []), self.cooldown
        )
        self.tech_checker = TechnicalChecker(config, self.cooldown)
        self.t_checker = TPatternChecker(config, self.cooldown)
        self.market_context = MarketContext()
        self.scorer = SignalScorer(config)
        self.merger = SignalMerger(config)
        self.gate = SignalGate(config)
        self.history: dict[str, list[dict]] = {}
        self.started_at = datetime.datetime.now()
        self.signals_fired_today = 0

    def process(self, quotes: list[dict]) -> list[dict]:
        index_quote = self.index_fetcher.fetch()
        self.t_checker.set_market_context(index_quote)

        market_ctx = self.market_context.analyze(index_quote)

        signals = []
        quote_map = {}
        for quote in quotes:
            code = quote["code"]
            quote_map[code] = quote
            if code not in self.history:
                self.history[code] = []
            self.history[code].append(quote)
            if len(self.history[code]) > 100:
                self.history[code] = self.history[code][-100:]

            try:
                signals.extend(self.price_checker.check(quote))
            except Exception as e:
                logger.warning("硬规则检查异常 %s: %s", code, e)

            try:
                signals.extend(self.tech_checker.check(quote, self.history[code]))
            except Exception as e:
                logger.warning("软规则检查异常 %s: %s", code, e)

            try:
                signals.extend(self.t_checker.check(quote, self.history[code]))
            except Exception as e:
                logger.warning("做T规则检查异常 %s: %s", code, e)

        signals = [
            s for s in signals
            if s.get("signal") not in BLACKLIST_SIGNALS
            and not s.get("signal", "").startswith("ma_touch")
        ]

        scored = []
        for s in signals:
            q = quote_map.get(s.get("stock", ""), {})
            ctx = {
                "market_5min_change": market_ctx.get("market_5min_change", 0.0),
                "intraday_pct": q.get("change_pct", 0.0),
                "volume_ratio": q.get("volume_ratio", 1.0),
                "all_signals": signals,
                "now": datetime.datetime.now(),
            }
            scored_s = self.scorer.score(s, ctx)
            if scored_s.get("score", 0) >= 30:
                scored.append(scored_s)

        merged = self.merger.merge(scored)

        final = [s for s in merged if self.gate.can_pass(s)]

        self.signals_fired_today += len(final)
        return final

    def get_status(self) -> dict:
        elapsed = datetime.datetime.now() - self.started_at
        stocks = []
        for s in self.config.get("stocks", []):
            stocks.append(f"{s['name']}({s['exchange']}{s['code']})")
        return {
            "stocks_monitored": stocks,
            "signals_fired_today": self.signals_fired_today,
            "started_at": self.started_at.strftime("%Y-%m-%d %H:%M:%S"),
            "elapsed": str(elapsed).split(".")[0],
        }
