"""Unit tests for packages.thai.nlp.normalize."""

from __future__ import annotations

import pytest

from packages.thai.nlp.normalize import (
    arabic_to_thai_digits,
    normalize_thai,
    thai_to_arabic_digits,
)

CASES = [
    ("เเละ", "และ"),
    ("เเม่", "แม่"),
    ("เเก้ว", "แก้ว"),
    ("เเตงโม", "แตงโม"),
    ("เที\u0e48\u0e35ยน", "เที\u0e48ยน".replace("ี\u0e48", "\u0e35\u0e48")),
    ("ก\u0e48\u0e34ง", "ก\u0e34\u0e48ง"),
    ("ป\u0e49\u0e38ย", "ป\u0e38\u0e49ย"),
    ("น\u0e4d\u0e32", "นำ"),
    ("น\u0e49\u0e33", "น้ำ"),
    ("น\u0e49\u0e4d\u0e32", "น้ำ"),
    ("สวัส\u200bดี", "สวัสดี"),
    ("ภาษา\u200cไทย\u200d", "ภาษาไทย"),
    ("\ufeffกรุงเทพ", "กรุงเทพ"),
    ("ก\u0e48\u0e48า", "ก\u0e48า"),
    ("ก\u0e49\u0e48า", "ก\u0e48า"),
    ("  สวัสดี   ครับ  ", "สวัสดี ครับ"),
    ("มี\t\tหลาย\tช่องว่าง", "มี หลาย ช่องว่าง"),
    ("ต\u0e49\u0e31ง", "ตั้ง"),
    ("พ\u0e48\u0e37อ", "พื่อ"),
    ("ส\u0e48\u0e36ง", "ซึ่ง".replace("ซ", "ส")),
    ("จ\u0e4a\u0e38๊บ", "จุ๊บ"),
    ("ม\u0e48\u0e39", "มู่"),
    ("เเดด", "แดด"),
    ("เเสง", "แสง"),
    ("เเมว", "แมว"),
    ("ท\u0e4d\u0e32งาน", "ทำงาน"),
    ("ค\u0e4d\u0e32ตอบ", "คำตอบ"),
    ("ร\u0e48\u0e34ม", "ริ่ม"),
    ("ป\u0e48\u0e32", "ป่า"),
    ("", ""),
]


@pytest.mark.parametrize(("raw", "expected"), CASES)
def test_normalize_thai_30_cases(raw: str, expected: str) -> None:
    assert normalize_thai(raw) == expected


def test_digit_conversions() -> None:
    assert thai_to_arabic_digits("พ.ศ. ๒๕๖๙") == "พ.ศ. 2569"
    assert arabic_to_thai_digits("2569") == "๒๕๖๙"
    assert normalize_thai("ราคา ๑๒๐ บาท", digits="arabic") == "ราคา 120 บาท"
    assert normalize_thai("ราคา 120 บาท", digits="thai") == "ราคา ๑๒๐ บาท"
