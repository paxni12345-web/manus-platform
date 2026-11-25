"""Spoken Thai date & time parser ('พรุ่งนี้บ่ายสาม', 'ศุกร์หน้า', etc.)."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from typing import Final
from zoneinfo import ZoneInfo

from packages.thai.nlp.normalize import thai_to_arabic_digits

_WEEKDAYS: Final[dict[str, int]] = {
    "จันทร์": 0,
    "อังคาร": 1,
    "พุธ": 2,
    "พฤหัส": 3,
    "พฤหัสบดี": 3,
    "ศุกร์": 4,
    "เสาร์": 5,
    "อาทิตย์": 6,
}

_THAI_NUM_WORDS: Final[dict[str, int]] = {
    "หนึ่ง": 1,
    "สอง": 2,
    "สาม": 3,
    "สี่": 4,
    "ห้า": 5,
    "หก": 6,
    "เจ็ด": 7,
    "แปด": 8,
    "เก้า": 9,
    "สิบ": 10,
    "สิบเอ็ด": 11,
}

_CLOCK_RE: Final[re.Pattern[str]] = re.compile(r"(\d{1,2}):(\d{2})")
_REL_DAYS_RE: Final[re.Pattern[str]] = re.compile(r"อีก\s*(\d+)\s*วัน")


def _extract_time(text: str) -> time | None:
    clock = _CLOCK_RE.search(text)
    if clock:
        return time(int(clock.group(1)), int(clock.group(2)))

    if "เที่ยงคืน" in text:
        return time(0, 0)
    if "เที่ยง" in text:
        return time(12, 0)

    # Spoken Thai hour patterns
    if "บ่ายโมง" in text:
        return time(13, 0)
    for word, val in _THAI_NUM_WORDS.items():
        if f"บ่าย{word}" in text:
            return time(12 + val, 0)
        if f"ตี{word}" in text:
            return time(val, 0)
        if f"{word}โมงเช้า" in text:
            return time(val, 0)
        if f"{word}โมงเย็น" in text:
            return time(12 + val if val < 7 else val, 0)
        if f"{word}ทุ่ม" in text:
            return time(18 + val, 0)

    m_afternoon = re.search(r"บ่าย\s*(\d{1,2})", text)
    if m_afternoon:
        hr = int(m_afternoon.group(1))
        return time(hr + 12 if hr < 12 else hr, 0)

    m_morning = re.search(r"(\d{1,2})\s*โมงเช้า", text)
    if m_morning:
        return time(int(m_morning.group(1)), 0)

    m_evening = re.search(r"(\d{1,2})\s*ทุ่ม", text)
    if m_evening:
        return time(18 + int(m_evening.group(1)), 0)

    m_generic = re.search(r"(\d{1,2})\s*โมง", text)
    if m_generic:
        hr = int(m_generic.group(1))
        return time(hr, 0)

    if "เช้า" in text:
        return time(9, 0)
    if "บ่าย" in text:
        return time(14, 0)
    if "เย็น" in text:
        return time(17, 0)
    return None


def parse_spoken_thai_datetime(
    text: str,
    *,
    now: datetime | None = None,
    tz: str = "Asia/Bangkok",
) -> datetime:
    """Parse spoken Thai relative date and time expressions in user timezone."""
    zone = ZoneInfo(tz)
    base = now.astimezone(zone) if now is not None else datetime.now(zone)
    cleaned = thai_to_arabic_digits(text.strip())
    if not cleaned:
        raise ValueError("Empty spoken date expression")

    target_date = base.date()
    matched_date = False

    if "มะรืน" in cleaned:
        target_date = target_date + timedelta(days=2)
        matched_date = True
    elif "พรุ่งนี้" in cleaned:
        target_date = target_date + timedelta(days=1)
        matched_date = True
    elif "เมื่อวาน" in cleaned:
        target_date = target_date - timedelta(days=1)
        matched_date = True
    elif "วันนี้" in cleaned:
        matched_date = True

    rel_match = _REL_DAYS_RE.search(cleaned)
    if rel_match:
        target_date = target_date + timedelta(days=int(rel_match.group(1)))
        matched_date = True

    for wd_name, wd_idx in _WEEKDAYS.items():
        if wd_name in cleaned:
            days_ahead = (wd_idx - target_date.weekday()) % 7
            if "หน้า" in cleaned:
                days_ahead = days_ahead + 7 if days_ahead == 0 else days_ahead
                if wd_idx <= base.weekday():
                    days_ahead = (wd_idx - base.weekday()) % 7 + 7
            elif days_ahead == 0:
                days_ahead = 7
            target_date = base.date() + timedelta(days=days_ahead)
            matched_date = True
            break

    parsed_time = _extract_time(cleaned)
    if not matched_date and parsed_time is None:
        raise ValueError(f"Could not parse Thai spoken datetime: {text!r}")

    final_time = parsed_time if parsed_time is not None else time(9, 0)
    return datetime.combine(target_date, final_time, tzinfo=zone)


__all__ = ["parse_spoken_thai_datetime"]
