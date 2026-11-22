"""Unit tests for spec_engine.response_mapper."""

from __future__ import annotations

from packages.connectors.spec_engine.response_mapper import (
    format_and_truncate,
    map_response,
)
from packages.connectors.spec_engine.schema import SpecResponseConfig


def test_missing_fields_do_not_crash() -> None:
    cfg = SpecResponseConfig(
        extract="$.data.items",
        fields={"id": "id", "missing": "nested.nonexistent.key"},
    )
    raw = {"data": {"items": [{"id": "1"}, {"id": "2", "nested": {}}]}}
    mapped = map_response(raw, cfg)
    assert mapped == [
        {"id": "1", "missing": None},
        {"id": "2", "missing": None},
    ]


def test_format_and_truncate_enforces_max_chars() -> None:
    text = format_and_truncate({"msg": "a" * 500}, max_chars=100)
    assert len(text) <= 100
    assert text.endswith("...[truncated]")
