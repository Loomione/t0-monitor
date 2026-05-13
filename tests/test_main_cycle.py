from datetime import datetime

import pytest

import main as monitor_main
from utils.trading_calendar import next_trading_session_start


class FakeFetcher:
    def __init__(self, quotes):
        self.quotes = quotes

    def fetch_all(self):
        return self.quotes


class FakeEngine:
    def __init__(self, quotes, signals=None):
        self.fetcher = FakeFetcher(quotes)
        self.signals = signals or []
        self.processed_quotes = None

    def process(self, quotes):
        self.processed_quotes = quotes
        return self.signals


def make_quote(**overrides):
    quote = {
        "code": "603929",
        "name": "亚翔集成",
        "price": 10.0,
        "prev_close": 9.8,
        "open": 9.9,
        "high": 10.2,
        "low": 9.7,
    }
    quote.update(overrides)
    return quote


def test_run_monitor_cycle_filters_quotes_before_engine(monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(monitor_main, "output_signals", lambda signals, mode, file_path: captured.extend(signals))
    signal = {"ts": "t", "stock": "603929", "signal": "add_zone", "level": 1, "price": 10, "msg": "x"}
    engine = FakeEngine([make_quote(), make_quote(price=0)], [signal])

    count = monitor_main.run_monitor_cycle(engine, {"monitor": {}}, "file", str(tmp_path / "signals.jsonl"))

    assert count == 1
    assert engine.processed_quotes == [make_quote()]
    assert captured == [signal]


def test_run_monitor_cycle_skips_engine_when_no_valid_quotes():
    engine = FakeEngine([make_quote(price=0)])

    count = monitor_main.run_monitor_cycle(engine, {"monitor": {}}, "silent", "signals.jsonl")

    assert count == 0
    assert engine.processed_quotes is None


def test_run_monitor_cycle_propagates_cycle_exceptions():
    class RaisingEngine(FakeEngine):
        def process(self, quotes):
            raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        monitor_main.run_monitor_cycle(RaisingEngine([make_quote()]), {"monitor": {}}, "silent", "signals.jsonl")


def test_next_trading_session_start_uses_configured_hours():
    config = {
        "monitor": {
            "trading_hours": {
                "morning_start": "9:45",
                "morning_end": "11:00",
                "afternoon_start": "13:15",
                "afternoon_end": "14:45",
            }
        }
    }

    assert next_trading_session_start(datetime(2026, 5, 14, 8, 0), config) == datetime(2026, 5, 14, 9, 45)
    assert next_trading_session_start(datetime(2026, 5, 14, 12, 0), config) == datetime(2026, 5, 14, 13, 15)
    assert next_trading_session_start(datetime(2026, 5, 14, 15, 0), config) == datetime(2026, 5, 15, 9, 45)
