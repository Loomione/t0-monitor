import datetime

from utils.trading_calendar import is_trading_day, is_trading_hours, next_trading_session_start


class TestIsTradingDay:
    def test_weekday(self):
        d = datetime.date(2026, 5, 14)
        assert is_trading_day(d) is True

    def test_weekend(self):
        d = datetime.date(2026, 5, 16)
        assert is_trading_day(d) is False

    def test_default_today(self):
        assert isinstance(is_trading_day(), bool)


class TestIsTradingHours:
    def setup_method(self):
        self.config = {
            "monitor": {
                "trading_hours": {
                    "morning_start": "9:30",
                    "morning_end": "11:30",
                    "afternoon_start": "13:00",
                    "afternoon_end": "15:00",
                }
            }
        }

    def test_morning_session(self):
        dt = datetime.datetime(2026, 5, 14, 10, 0, 0)
        assert is_trading_hours(dt, self.config) is True

    def test_lunch_break(self):
        dt = datetime.datetime(2026, 5, 14, 12, 0, 0)
        assert is_trading_hours(dt, self.config) is False

    def test_afternoon_session(self):
        dt = datetime.datetime(2026, 5, 14, 14, 0, 0)
        assert is_trading_hours(dt, self.config) is True

    def test_after_close(self):
        dt = datetime.datetime(2026, 5, 14, 15, 30, 0)
        assert is_trading_hours(dt, self.config) is False

    def test_weekend_non_trading(self):
        dt = datetime.datetime(2026, 5, 16, 10, 0, 0)
        assert is_trading_hours(dt, self.config) is False


class TestNextTradingSessionStart:
    def test_before_morning(self):
        dt = datetime.datetime(2026, 5, 14, 8, 0, 0)
        result = next_trading_session_start(dt)
        assert result == datetime.datetime(2026, 5, 14, 9, 30, 0)

    def test_between_sessions(self):
        dt = datetime.datetime(2026, 5, 14, 12, 0, 0)
        result = next_trading_session_start(dt)
        assert result == datetime.datetime(2026, 5, 14, 13, 0, 0)

    def test_after_close(self):
        dt = datetime.datetime(2026, 5, 14, 16, 0, 0)
        result = next_trading_session_start(dt)
        assert result == datetime.datetime(2026, 5, 15, 9, 30, 0)
