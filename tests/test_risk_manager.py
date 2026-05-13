from risk_manager import RiskManager


def make_signal(**overrides):
    signal = {
        "signal_id": "s1",
        "stock": "603929",
        "signal": "add_zone",
        "direction": "long",
        "score": 40,
    }
    signal.update(overrides)
    return signal


def test_default_risk_manager_passes_signal():
    result = RiskManager({}).assess(make_signal(), {"per_stock": {}, "per_direction": {}})

    assert result["risk_status"] == "passed"
    assert result["risk_reasons"] == []
    assert "risk_checked_at" in result


def test_blocks_configured_signal_type_and_direction():
    manager = RiskManager({"risk": {"blocked_signal_types": ["add_zone"], "allowed_directions": ["short"]}})

    result = manager.assess(make_signal())

    assert result["risk_status"] == "blocked"
    assert "blocked_signal_type:add_zone" in result["risk_reasons"]
    assert "direction_not_allowed:long" in result["risk_reasons"]


def test_min_score_does_not_block_stop_loss():
    manager = RiskManager({"risk": {"min_score": 80}})

    result = manager.assess(make_signal(signal="stop_loss", score=10))

    assert result["risk_status"] == "passed"


def test_daily_limits_use_passed_state_counts():
    manager = RiskManager({"risk": {"max_per_stock_per_day": 2, "max_per_direction_per_day": 3}})
    counts = {"per_stock": {"603929": 2}, "per_direction": {"long": 3}}

    result = manager.assess(make_signal(), counts)

    assert result["risk_status"] == "blocked"
    assert "max_per_stock_per_day:603929" in result["risk_reasons"]
    assert "max_per_direction_per_day:long" in result["risk_reasons"]


def test_disabled_risk_manager_always_passes():
    manager = RiskManager({"risk": {"enabled": False, "blocked_signal_types": ["add_zone"], "min_score": 99}})

    result = manager.assess(make_signal(score=1))

    assert result["risk_status"] == "passed"
    assert result["risk_reasons"] == []
