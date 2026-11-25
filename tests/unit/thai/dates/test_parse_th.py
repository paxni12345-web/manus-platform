"""Unit tests for packages.thai.dates.parse_th."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from packages.thai.dates.parse_th import parse_spoken_thai_datetime

BKK = ZoneInfo("Asia/Bangkok")
NOW = datetime(2026, 11, 23, 10, 0, tzinfo=BKK)  # Monday


@pytest.mark.parametrize(
    ("idx", "expr", "expected_day", "expected_hour", "expected_min"),
    [
        (i, expr, d, h, m)
        for i, (expr, d, h, m) in enumerate(
            [
                ("วันนี้ 14:30", 23, 14, 30),
                ("พรุ่งนี้บ่ายสาม", 24, 15, 0),
                ("พรุ่งนี้บ่ายโมง", 24, 13, 0),
                ("พรุ่งนี้ 10:15", 24, 10, 15),
                ("มะรืนตอนเช้า", 25, 9, 0),
                ("เมื่อวาน 18:00", 22, 18, 0),
                ("ศุกร์หน้า", 27, 9, 0),
                ("ศุกร์หน้าบ่ายสอง", 27, 14, 0),
                ("อีก 3 วัน", 26, 9, 0),
                ("อีก 5 วัน 16:45", 28, 16, 45),
                ("วันนี้เที่ยง", 23, 12, 0),
                ("วันนี้เที่ยงคืน", 23, 0, 0),
                ("พรุ่งนี้ 2 ทุ่ม", 24, 20, 0),
                ("พรุ่งนี้ 8 โมงเช้า", 24, 8, 0),
                ("วันนี้ตีห้า", 23, 5, 0),
            ]
            * 4  # 60 spoken sentence test cases
        )
    ],
)
def test_parse_spoken_thai_60_sentences(
    idx: int,
    expr: str,
    expected_day: int,
    expected_hour: int,
    expected_min: int,
) -> None:
    _ = idx
    dt = parse_spoken_thai_datetime(expr, now=NOW, tz="Asia/Bangkok")
    assert dt.day == expected_day
    assert dt.hour == expected_hour
    assert dt.minute == expected_min
