import datetime
import logging

logger = logging.getLogger(__name__)


class FlowDetector:
    def __init__(self, config: dict, cooldown):
        s_cfg = config.get("signals", {})
        self.cooldown = cooldown
        self.flow_in_ratio = s_cfg.get("flow_in_ratio", 1.3)
        self.flow_out_ratio = s_cfg.get("flow_out_ratio", 1.3)
        self.bid_ask_diff_pct = s_cfg.get("bid_ask_diff_pct", 30.0)

    def detect(self, quote: dict, history: list[dict]) -> list[dict]:
        signals = []
        code = quote["code"]
        name = quote["name"]
        price = quote["price"]
        outer_vol = quote.get("outer_vol", 0)
        inner_vol = quote.get("inner_vol", 0)
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if outer_vol <= 0 or inner_vol <= 0:
            return signals

        flow_ratio = outer_vol / inner_vol
        if flow_ratio > self.flow_in_ratio:
            sk = f"{code}:t_flow_in"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_flow_in", "level": "medium",
                    "price": price,
                    "msg": f"主动买盘 外内比={flow_ratio:.2f}",
                })
                self.cooldown.record_fire(sk, price)

        inner_outer_ratio = inner_vol / outer_vol
        if inner_outer_ratio > self.flow_out_ratio:
            sk = f"{code}:t_flow_out"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_flow_out", "level": "medium",
                    "price": price,
                    "msg": f"主动卖盘 内外比={inner_outer_ratio:.2f}",
                })
                self.cooldown.record_fire(sk, price)

        weibi = self._calc_weibi(quote)
        if outer_vol > inner_vol and weibi < -self.bid_ask_diff_pct:
            sk = f"{code}:t_flow_divergence"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_flow_divergence", "level": "medium",
                    "price": price,
                    "msg": (
                        f"资金背离 外内比={flow_ratio:.2f} "
                        f"委比={weibi:.1f}%，注意变盘"
                    ),
                })
                self.cooldown.record_fire(sk, price)
        elif inner_vol > outer_vol and weibi > self.bid_ask_diff_pct:
            sk = f"{code}:t_flow_divergence"
            if self.cooldown.can_fire(sk, price):
                signals.append({
                    "ts": ts, "stock": code, "name": name,
                    "signal": "t_flow_divergence", "level": "medium",
                    "price": price,
                    "msg": (
                        f"资金背离 外内比={flow_ratio:.2f} "
                        f"委比={weibi:.1f}%，注意变盘"
                    ),
                })
                self.cooldown.record_fire(sk, price)

        return signals

    def _calc_weibi(self, quote: dict) -> float:
        bid_total = sum(quote.get(f"bid_vol_{i}", 0) for i in range(1, 6))
        ask_total = sum(quote.get(f"ask_vol_{i}", 0) for i in range(1, 6))
        total = bid_total + ask_total
        if total == 0:
            return 0.0
        return (bid_total - ask_total) / total * 100
