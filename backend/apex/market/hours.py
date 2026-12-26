"""New York Stock Exchange calendar, computed rather than downloaded."""

from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

from ..clock import now

NEW_YORK = ZoneInfo("America/New_York")
OPEN, CLOSE, HALF_CLOSE = time(9, 30), time(16, 0), time(13, 0)


def _nth(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(year, month, day + 1)


def _observed(day: date) -> date:
    return day - timedelta(1) if day.weekday() == 5 else day + timedelta(1) if day.weekday() == 6 else day


@lru_cache(maxsize=32)
def holidays(year: int) -> dict[date, str]:
    memorial = date(year, 5, 31)
    out = {
        _nth(year, 1, 0, 3): "Martin Luther King Jr. Day", _nth(year, 2, 0, 3): "Presidents' Day",
        _easter(year) - timedelta(2): "Good Friday", memorial - timedelta(memorial.weekday()): "Memorial Day",
        _observed(date(year, 7, 4)): "Independence Day", _nth(year, 9, 0, 1): "Labor Day",
        _nth(year, 11, 3, 4): "Thanksgiving", _observed(date(year, 12, 25)): "Christmas",
    }
    if year >= 2022:
        out[_observed(date(year, 6, 19))] = "Juneteenth"
    # The exchange does not move New Year's Day to a Friday in the old year.
    if date(year, 1, 1).weekday() != 5:
        out[_observed(date(year, 1, 1))] = "New Year's Day"
    return out


def close_time(day: date) -> time | None:
    """Closing time in New York, or None when the exchange does not open that day."""
    if day.weekday() >= 5 or day in holidays(day.year):
        return None
    after_thanksgiving = _nth(day.year, 11, 3, 4) + timedelta(1)
    if (day.month, day.day) in ((7, 3), (12, 24)) or day == after_thanksgiving:
        return HALF_CLOSE
    return CLOSE


def market_status(at: float | None = None) -> dict[str, Any]:
    moment = datetime.fromtimestamp(now() if at is None else at, NEW_YORK)
    close = close_time(moment.date())
    is_open = bool(close and OPEN <= moment.time() < close)
    day = moment.date()
    if not (close and moment.time() < OPEN):
        day += timedelta(1)
        while close_time(day) is None:
            day += timedelta(1)
    next_open = datetime.combine(day, OPEN, NEW_YORK).astimezone(UTC).timestamp()
    reason = ("" if is_open else holidays(moment.year).get(moment.date())
              or ("Weekend" if moment.weekday() >= 5 else "Outside trading hours"))
    return {"open": is_open, "reason": reason, "next_open": None if is_open else next_open,
            "closes_at": datetime.combine(moment.date(), close, NEW_YORK).timestamp() if is_open else None}


def last_session_settled(at: float | None = None) -> float:
    """When the newest finished session had its final prices: 16:30 in New York, which includes the delay of free sources."""
    moment = datetime.fromtimestamp(now() if at is None else at, NEW_YORK)
    day = moment.date() if moment.time() >= time(16, 30) else moment.date() - timedelta(1)
    while close_time(day) is None:
        day -= timedelta(1)
    return datetime.combine(day, time(16, 30), NEW_YORK).timestamp()
