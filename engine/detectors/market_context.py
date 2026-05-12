import time

DROP_FILTER_PCT = -0.5
SURGE_FILTER_PCT = 0.8
STABILIZATION_AMPLITUDE = 0.3


class MarketContext:
    def __init__(self):
        self._index_history: list[dict] = []

    def set_market_context(self, index_quote: dict | None):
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

    def _stabilization(self) -> bool:
        if len(self._index_history) < 2:
            return False
        prices = [e["price"] for e in self._index_history[-100:]]
        if not prices:
            return False
        amp = (max(prices) - min(prices)) / prices[0] * 100
        return amp < STABILIZATION_AMPLITUDE

    def analyze(self, index_quote: dict | None = None) -> dict:
        if index_quote is not None:
            self.set_market_context(index_quote)
        market_5min = self._market_5min_change()
        return {
            "market_5min_change": market_5min,
            "block_long": market_5min < DROP_FILTER_PCT,
            "block_short": market_5min > SURGE_FILTER_PCT,
            "stabilization": self._stabilization(),
        }
