import json

from signal_state_store import SignalStateStore


def test_state_store_starts_fresh_when_state_is_corrupt(tmp_path):
    state_path = tmp_path / "state.json"
    audit_path = tmp_path / "audit.jsonl"
    state_path.write_text("not json", encoding="utf-8")

    store = SignalStateStore(str(state_path), str(audit_path))

    assert not store.has_seen("s1")
    assert store.daily_counts() == {"per_stock": {}, "per_direction": {}}


def test_state_store_persists_seen_ids_and_counts(tmp_path):
    state_path = tmp_path / "state.json"
    audit_path = tmp_path / "audit.jsonl"
    store = SignalStateStore(str(state_path), str(audit_path))

    store.mark_seen("s1")
    store.record_approved({"stock": "603929", "direction": "long"})

    reloaded = SignalStateStore(str(state_path), str(audit_path))
    assert reloaded.has_seen("s1")
    assert reloaded.daily_counts() == {"per_stock": {"603929": 1}, "per_direction": {"long": 1}}


def test_state_store_resets_stale_daily_counts(tmp_path):
    state_path = tmp_path / "state.json"
    audit_path = tmp_path / "audit.jsonl"
    state_path.write_text(json.dumps({
        "seen_signal_ids": ["s1"],
        "daily": {"date": "2000-01-01", "per_stock": {"603929": 4}, "per_direction": {"long": 2}},
    }), encoding="utf-8")

    store = SignalStateStore(str(state_path), str(audit_path))

    assert store.has_seen("s1")
    assert store.daily_counts() == {"per_stock": {}, "per_direction": {}}


def test_state_store_appends_jsonl_audit_events(tmp_path):
    state_path = tmp_path / "state.json"
    audit_path = tmp_path / "audit.jsonl"
    store = SignalStateStore(str(state_path), str(audit_path))

    store.append_audit("generated", {"signal_id": "s1"})

    event = json.loads(audit_path.read_text(encoding="utf-8"))
    assert event["event_type"] == "generated"
    assert event["signal_id"] == "s1"
    assert "audit_at" in event
