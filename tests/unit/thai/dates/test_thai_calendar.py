"""Unit tests for packages.thai.dates.thai_calendar."""

from __future__ import annotations

from datetime import date

from packages.thai.dates.thai_calendar import (
    get_thai_holidays,
    is_thai_holiday,
    register_lunar_holidays,
)


def test_thai_calendar_holidays() -> None:
    holidays = get_thai_holidays(2026)
    assert len(holidays) >= 15
    songkran = is_thai_holiday(date(2026, 4, 13))
    assert songkran is not None
    assert songkran.name_th == "วันสงกรานต์"

    register_lunar_holidays(2027, [(2, 21, "วันมาฆบูชา", "Makha Bucha Day", True)])
    assert is_thai_holiday(date(2027, 2, 21)) is not None
