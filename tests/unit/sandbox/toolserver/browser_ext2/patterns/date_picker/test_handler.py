"""Unit tests for date_picker pattern handler."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.date_picker.handler import (
    HANDLER,
    DatePickerHandler,
)

_PATTERN_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/date_picker"
)


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert HANDLER.pattern_id == "date_picker"


def test_scenarios_yaml() -> None:
    data: dict[str, Any] = yaml.safe_load(
        (_PATTERN_DIR / "scenarios.yaml").read_text(encoding="utf-8")
    )
    fixture_html = (_PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    handler = DatePickerHandler()

    for sc in data["scenarios"]:
        raw_html = fixture_html if sc.get("use_fixture") else sc["html"]
        snap = snapshot_from_html(raw_html, metadata=sc.get("metadata"))
        assert handler.detect(snap) is sc["expected_detected"], sc["name"]

        result = handler.handle(snap)
        assert result.detected is sc["expected_detected"], sc["name"]
        assert result.succeeded is sc["expected_succeeded"], sc["name"]

        if "expected_era" in sc:
            assert result.extracted["era"] == sc["expected_era"]
            assert result.extracted["display_year"] == sc["expected_display_year"]
            assert result.actions[0].selector == sc["expected_selector"]

        if "after_html" in sc:
            after = snapshot_from_html(sc["after_html"])
            assert handler.verify(snap, after) is sc["expected_verified"], sc["name"]


def test_missing_target_date_hands_off() -> None:
    fixture_html = (_PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    snap = snapshot_from_html(fixture_html)
    result = HANDLER.handle(snap)
    assert result.detected is True
    assert result.succeeded is False
    assert result.requires_handoff is True
