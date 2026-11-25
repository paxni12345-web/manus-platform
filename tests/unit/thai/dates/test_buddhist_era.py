"""Unit tests for packages.thai.dates.buddhist_era."""

from __future__ import annotations

from datetime import date

import pytest

from packages.thai.dates.buddhist_era import (
    be_to_ce,
    ce_to_be,
    format_thai_date,
    parse_thai_date,
)


def test_buddhist_era_and_leap_day() -> None:
    assert ce_to_be(2024) == 2567
    assert be_to_ce(2567) == 2024

    leap = date(2024, 2, 29)
    assert format_thai_date(leap, style="full") == "29 กุมภาพันธ์ พ.ศ. 2567"
    assert format_thai_date(leap, style="short") == "29 ก.พ. 2567"
    assert format_thai_date(leap, style="numeric") == "29/02/2567"

    assert parse_thai_date("29 ก.พ. 2567") == leap
    assert parse_thai_date("29/02/2567") == leap

    with pytest.raises(ValueError):
        parse_thai_date("29 ก.พ. 2568")  # 2025 is not a leap year
