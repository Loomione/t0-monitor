import json

from output import adapters


def setup_function():
    adapters._RECENT_SIGNAL_IDS.clear()
    adapters._RECENT_SIGNAL_ID_ORDER.clear()


def make_signal(**overrides):
    signal = {
        "ts": "2026-05-14 10:00:00",
        "stock": "603929",
        "name": "亚翔集成",
        "signal": "add_zone",
        "level": 180,
        "price": 179.8,
        "msg": "test",
    }
    signal.update(overrides)
    return signal


def test_enrich_signal_adds_stable_id_and_emitted_at():
    enriched = adapters.enrich_signal(make_signal(), emitted_at="2026-05-14T10:00:01")

    assert enriched["signal_id"] == "2026-05-14 10:00:00|603929|add_zone|180|179.8"
    assert enriched["emitted_at"] == "2026-05-14T10:00:01"


def test_file_output_creates_directory_and_dedups_recent_ids(tmp_path):
    path = tmp_path / "nested" / "signals.jsonl"
    signal = make_signal(signal_id="fixed-id")

    results = adapters.output_signals([signal, dict(signal)], "file", str(path))

    lines = path.read_text(encoding="utf-8").splitlines()

    assert [result["status"] for result in results] == ["sent", "deduped"]
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["signal_id"] == "fixed-id"
    assert "emitted_at" in payload


def test_stdout_output_keeps_json_signal_metadata(capsys):
    results = adapters.output_signals([make_signal()], "stdout")
    payload = json.loads(capsys.readouterr().out)

    assert results[0]["status"] == "sent"
    assert results[0]["mode"] == "stdout"
    assert "signal_id" in payload
    assert "emitted_at" in payload


def test_silent_output_returns_skipped_result_without_output(capsys):
    results = adapters.output_signals([make_signal(signal_id="silent-id")], "silent")

    assert capsys.readouterr().out == ""
    assert results == [{"signal_id": "silent-id", "mode": "silent", "status": "skipped", "error": None}]
