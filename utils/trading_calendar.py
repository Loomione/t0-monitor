#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def is_trading_day(date: Optional[datetime.date] = None) -> bool:
    if date is None:
        date = datetime.date.today()
    return date.weekday() < 5


def _parse_time(time_str: str) -> tuple:
    parts = time_str.strip().split(":")
    return int(parts[0]), int(parts[1])


def is_trading_hours(
    now: Optional[datetime.datetime] = None,
    config: Optional[dict] = None,
) -> bool:
    if now is None:
        now = datetime.datetime.now()

    if not is_trading_day(now.date()):
        return False

    if config is None:
        config = {}
    th = config.get("monitor", {}).get("trading_hours", {})

    ms = _parse_time(th.get("morning_start", "9:30"))
    me = _parse_time(th.get("morning_end", "11:30"))
    as_ = _parse_time(th.get("afternoon_start", "13:00"))
    ae = _parse_time(th.get("afternoon_end", "15:00"))

    hm = (now.hour, now.minute)
    if ms <= hm < me:
        return True
    if as_ <= hm < ae:
        return True
    return False


def next_trading_session_start(
    now: Optional[datetime.datetime] = None,
    config: Optional[dict] = None,
) -> Optional[datetime.datetime]:
    if now is None:
        now = datetime.datetime.now()

    if config is None:
        config = {}
    th = config.get("monitor", {}).get("trading_hours", {})

    morning_start = _parse_time(th.get("morning_start", "9:30"))
    morning_end = _parse_time(th.get("morning_end", "11:30"))
    afternoon_start = _parse_time(th.get("afternoon_start", "13:00"))
    afternoon_end = _parse_time(th.get("afternoon_end", "15:00"))

    hm = (now.hour, now.minute)

    if hm < morning_start:
        return now.replace(hour=morning_start[0], minute=morning_start[1], second=0, microsecond=0)

    if hm < morning_end:
        return None

    if hm < afternoon_start:
        return now.replace(hour=afternoon_start[0], minute=afternoon_start[1], second=0, microsecond=0)

    if hm < afternoon_end:
        return None

    day = now.date()
    while True:
        day += datetime.timedelta(days=1)
        if is_trading_day(day):
            return datetime.datetime.combine(day, datetime.time(morning_start[0], morning_start[1], 0))
