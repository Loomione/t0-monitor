import json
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
    def fake_output_signals(signals, mode, file_path):
        captured.extend(signals)
        return [{"signal_id": signals[0]["signal_id"], "mode": mode, "status": "sent", "error": None}]

    monkeypatch.setattr(monitor_main, "output_signals", fake_output_signals)
    signal = {"ts": "t", "stock": "603929", "signal": "add_zone", "level": 1, "price": 10, "msg": "x"}
    engine = FakeEngine([make_quote(), make_quote(price=0)], [signal])

    config = {"monitor": {}, "state": {"state_path": str(tmp_path / "state.json"), "audit_path": str(tmp_path / "audit.jsonl")}}
    count = monitor_main.run_monitor_cycle(engine, config, "file", str(tmp_path / "signals.jsonl"))

    assert count == 1
    assert engine.processed_quotes == [make_quote()]
    assert captured[0] | signal == captured[0]
    assert captured[0]["signal_id"] == "t|603929|add_zone|1|10"
    assert captured[0]["risk_status"] == "passed"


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


def test_run_monitor_cycle_suppresses_persistent_duplicates(tmp_path):
    signal = {"ts": "t", "stock": "603929", "signal": "add_zone", "level": 1, "price": 10, "msg": "x", "score": 40, "direction": "long"}
    config = {"monitor": {}, "state": {"state_path": str(tmp_path / "state.json"), "audit_path": str(tmp_path / "audit.jsonl")}}
    path = tmp_path / "signals.jsonl"

    first = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(path))
    second = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(path))

    assert first == 1
    assert second == 0
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1
    events = [json.loads(line)["event_type"] for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert "generated" in events
    assert "duplicate" in events
    assert "output_result" in events


def test_run_monitor_cycle_blocks_risk_before_output(tmp_path):
    signal = {"ts": "t", "stock": "603929", "signal": "add_zone", "level": 1, "price": 10, "msg": "x", "score": 10, "direction": "long"}
    config = {
        "monitor": {},
        "risk": {"min_score": 30},
        "state": {"state_path": str(tmp_path / "state.json"), "audit_path": str(tmp_path / "audit.jsonl")},
    }
    path = tmp_path / "signals.jsonl"

    count = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(path))

    assert count == 0
    assert not path.exists()
    events = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [event["event_type"] for event in events] == ["generated", "risk_blocked"]
    assert events[-1]["risk_status"] == "blocked"


def test_run_monitor_cycle_retries_risk_blocked_signals(tmp_path):
    signal = {"ts": "t", "stock": "603929", "signal": "add_zone", "level": 1, "price": 10, "msg": "x", "score": 10, "direction": "long"}
    config = {
        "monitor": {},
        "risk": {"min_score": 30},
        "state": {"state_path": str(tmp_path / "state.json"), "audit_path": str(tmp_path / "audit.jsonl")},
    }

    first = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(tmp_path / "signals.jsonl"))
    second = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(tmp_path / "signals.jsonl"))

    store = monitor_main.SignalStateStore.from_config(config)
    events = [json.loads(line)["event_type"] for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]

    assert first == 0
    assert second == 0
    assert not store.has_seen("t|603929|add_zone|1|10")
    assert events == ["generated", "risk_blocked", "generated", "risk_blocked"]


def test_run_monitor_cycle_retries_failed_output(tmp_path, monkeypatch):
    signal = {"ts": "t", "stock": "603929", "signal": "add_zone", "level": 1, "price": 10, "msg": "x", "score": 40, "direction": "long"}
    config = {
        "monitor": {},
        "state": {"state_path": str(tmp_path / "state.json"), "audit_path": str(tmp_path / "audit.jsonl")},
    }
    attempts = []

    def fake_output_signals(signals, mode, file_path):
        attempts.append(mode)
        status = "failed" if len(attempts) == 1 else "sent"
        return [{"signal_id": signals[0]["signal_id"], "mode": mode, "status": status, "error": "boom" if status == "failed" else None}]

    monkeypatch.setattr(monitor_main, "output_signals", fake_output_signals)

    first = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(tmp_path / "signals.jsonl"))
    store_after_first = monitor_main.SignalStateStore.from_config(config)
    second = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "file", str(tmp_path / "signals.jsonl"))
    store_after_second = monitor_main.SignalStateStore.from_config(config)

    events = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]

    assert first == 0
    assert second == 1
    assert not store_after_first.has_seen("t|603929|add_zone|1|10")
    assert store_after_second.has_seen("t|603929|add_zone|1|10")
    assert [event["status"] for event in events if event["event_type"] == "output_result"] == ["failed", "sent"]


def test_run_monitor_cycle_returns_approved_output_attempts_for_silent(tmp_path):
    signal = {"ts": "t", "stock": "603929", "signal": "stop_loss", "level": 1, "price": 10, "msg": "x", "score": 0, "direction": "short"}
    config = {"monitor": {}, "risk": {"min_score": 99}, "state": {"state_path": str(tmp_path / "state.json"), "audit_path": str(tmp_path / "audit.jsonl")}}

    count = monitor_main.run_monitor_cycle(FakeEngine([make_quote()], [signal]), config, "silent", "signals.jsonl")

    assert count == 1
    events = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert events[-1]["status"] == "skipped"
