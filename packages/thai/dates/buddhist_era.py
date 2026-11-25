"""Thai Buddhist Era (พ.ศ.) <-> Common Era (ค.ศ.) conversion & date formatting."""

from __future__ import annotations

import re
from datetime import date
from typing import Final, Literal

ThaiDateStyle = Literal["full", "short", "numeric"]

BE_OFFSET: Final[int] = 543

THAI_MONTHS_FULL: Final[tuple[str, ...]] = (
    "มกราคม",
    "กุมภาพันธ์",
    "มีนาคม",
    "เมษายน",
    "พฤษภาคม",
    "มิถุนายน",
    "กรกฎาคม",
    "สิงหาคม",
    "กันยายน",
    "ตุลาคม",
    "พฤศจิกายน",
    "ธันวาคม",
)

THAI_MONTHS_SHORT: Final[tuple[str, ...]] = (
    "ม.ค.",
    "ก.พ.",
    "มี.ค.",
    "เม.ย.",
    "พ.ค.",
    "มิ.ย.",
    "ก.ค.",
    "ส.ค.",
    "ก.ย.",
    "ต.ค.",
    "พ.ย.",
    "ธ.ค.",
)

_MONTH_LOOKUP: Final[dict[str, int]] = {
    **{name: idx + 1 for idx, name in enumerate(THAI_MONTHS_FULL)},
    **{name: idx + 1 for idx, name in enumerate(THAI_MONTHS_SHORT)},
}

_TEXT_DATE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*(\d{1,2})\s+([^\s\d]+)\s+(?:พ\.ศ\.\s*)?(\d{4})\s*$"
)
_NUMERIC_DATE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*$"
)


def ce_to_be(ce_year: int) -> int:
    """Convert Common Era (ค.ศ.) year to Buddhist Era (พ.ศ.)."""
    return ce_year + BE_OFFSET


def be_to_ce(be_year: int) -> int:
    """Convert Buddhist Era (พ.ศ.) year to Common Era (ค.ศ.)."""
    return be_year - BE_OFFSET


def format_thai_date(value: date, *, style: ThaiDateStyle = "full") -> str:
    """Format a date into Thai Buddhist Era ('full', 'short', or 'numeric')."""
    be_year = ce_to_be(value.year)
    if style == "full":
        month = THAI_MONTHS_FULL[value.month - 1]
        return f"{value.day} {month} พ.ศ. {be_year}"
    if style == "short":
        month = THAI_MONTHS_SHORT[value.month - 1]
        return f"{value.day} {month} {be_year}"
    if style == "numeric":
        return f"{value.day:02d}/{value.month:02d}/{be_year}"
    raise ValueError(f"Unsupported Thai date style: {style!r}")


def parse_thai_date(text: str, *, assume_be: bool = True) -> date:
    """Parse a Thai date string (full, short, or dd/mm/yyyy) into a date."""
    match_text = _TEXT_DATE_RE.match(text)
    if match_text:
        day = int(match_text.group(1))
        month_token = match_text.group(2)
        year_raw = int(match_text.group(3))
        month = _MONTH_LOOKUP.get(month_token)
        if month is None:
            raise ValueError(f"Unknown Thai month: {month_token!r}")
        ce_year = be_to_ce(year_raw) if (assume_be or year_raw >= 2400) else year_raw
        return date(ce_year, month, day)

    match_num = _NUMERIC_DATE_RE.match(text)
    if match_num:
        day = int(match_num.group(1))
        month = int(match_num.group(2))
        year_raw = int(match_num.group(3))
        ce_year = be_to_ce(year_raw) if (assume_be or year_raw >= 2400) else year_raw
        return date(ce_year, month, day)

    raise ValueError(f"Cannot parse Thai date from {text!r}")


__all__ = [
    "BE_OFFSET",
    "THAI_MONTHS_FULL",
    "THAI_MONTHS_SHORT",
    "ThaiDateStyle",
    "be_to_ce",
    "ce_to_be",
    "format_thai_date",
    "parse_thai_date",
]
