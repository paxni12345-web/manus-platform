"""Unit tests for packages.channels.line_ext.flex_builder."""

from __future__ import annotations

from packages.channels.line_ext.flex_builder import (
    build_flex_bubble,
    build_flex_message,
    validate_flex_payload,
)


def test_flex_builder_passes_schema_and_wraps_long_thai() -> None:
    long_thai = "กรุงเทพมหานครเป็นเมืองหลวงของประเทศไทยและมีสถานที่สำคัญมากมาย"
    bubble = build_flex_bubble("รายงาน", [long_thai], wrap_width=20)
    msg = build_flex_message("รายงานสรุป", bubble)
    res = validate_flex_payload(msg)
    assert res.valid is True
    assert res.errors == ()
    body_text = bubble["body"]["contents"][1]["text"]
    assert "\n" in body_text
