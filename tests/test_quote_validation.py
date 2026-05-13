from datetime import datetime, timedelta

from data.quote_fetcher import filter_valid_quotes, validate_quote


def make_quote(**overrides):
    quote = {
        "code": "603929",
        "name": "亚翔集成",
        "price": 10.0,
        "prev_close": 9.8,
        "open": 9.9,
        "high": 10.2,
        "low": 9.7,
        "fetched_at": datetime(2026, 5, 14, 10, 0, 0).isoformat(),
        "source": "tencent",
    }
    quote.update(overrides)
    return quote


def test_valid_quote_accepts_metadata():
    ok, reason = validate_quote(
        make_quote(),
        config={"monitor": {"max_quote_age_seconds": 15}},
        now=datetime(2026, 5, 14, 10, 0, 5),
    )

    assert ok is True
    assert reason == "ok"


def test_missing_fetched_at_keeps_backward_compatibility():
    quote = make_quote()
    quote.pop("fetched_at")

    ok, _ = validate_quote(quote, now=datetime(2026, 5, 14, 10, 0, 5))

    assert ok is True


def test_rejects_stale_quote():
    ok, reason = validate_quote(
        make_quote(fetched_at=datetime(2026, 5, 14, 9, 59, 0).isoformat()),
        config={"monitor": {"max_quote_age_seconds": 10}},
        now=datetime(2026, 5, 14, 10, 0, 0),
    )

    assert ok is False
    assert reason == "stale quote"


def test_rejects_bad_price_and_relationships():
    assert validate_quote(make_quote(price=0))[0] is False
    assert validate_quote(make_quote(high=9.9), now=datetime.now())[0] is False
    assert validate_quote(make_quote(low=10.1), now=datetime.now())[0] is False


def test_filters_only_valid_quotes():
    now = datetime.now()
    quotes = [
        make_quote(fetched_at=(now - timedelta(seconds=1)).isoformat()),
        make_quote(code="", fetched_at=(now - timedelta(seconds=1)).isoformat()),
    ]

    result = filter_valid_quotes(quotes, config={"monitor": {"max_quote_age_seconds": 5}}, now=now)

    assert len(result) == 1
    assert result[0]["code"] == "603929"
