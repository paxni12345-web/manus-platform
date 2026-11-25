"""Unit tests for packages.thai.nlp.title_handler."""

from __future__ import annotations

from packages.thai.nlp.title_handler import (
    abbreviate_title,
    expand_title,
    format_thai_title,
    parse_thai_title,
)


def test_parse_and_format_titles() -> None:
    parsed = parse_thai_title("ดร. ศ. สมชาย ใจดี")
    assert parsed.titles == ("ดร.", "ศ.")
    assert parsed.name == "สมชาย ใจดี"
    assert format_thai_title(parsed, style="abbrev") == "ศ. ดร. สมชาย ใจดี"
    assert format_thai_title(parsed, style="full") == "ศาสตราจารย์ ด็อกเตอร์ สมชาย ใจดี"
    assert expand_title("พล.ต.อ.") == "พลตำรวจเอก"
    assert abbreviate_title("นางสาว") == "น.ส."
