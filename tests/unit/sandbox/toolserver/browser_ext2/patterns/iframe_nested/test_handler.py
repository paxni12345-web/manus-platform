"""Unit tests for iframe_nested pattern handler."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.iframe_nested.handler import (
    HANDLER,
    IframeNestedHandler,
)

_PATTERN_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/iframe_nested"
)


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert HANDLER.pattern_id == "iframe_nested"


def test_scenarios_yaml() -> None:
    data: dict[str, Any] = yaml.safe_load(
        (_PATTERN_DIR / "scenarios.yaml").read_text(encoding="utf-8")
    )
    fixture_html = (_PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    handler = IframeNestedHandler()

    for sc in data["scenarios"]:
        raw_html = fixture_html if sc.get("use_fixture") else sc["html"]
        snap = snapshot_from_html(raw_html)
        assert handler.detect(snap) is sc["expected_detected"], sc["name"]

        result = handler.handle(snap)
        assert result.detected is sc["expected_detected"], sc["name"]
        assert result.succeeded is sc["expected_succeeded"], sc["name"]
        assert result.requires_handoff is sc["expected_handoff"], sc["name"]
        assert len(result.actions) == sc["expected_action_count"], sc["name"]

        if "after_metadata" in sc:
            after = snapshot_from_html(raw_html, metadata=sc["after_metadata"])
            assert handler.verify(snap, after) is sc["expected_verified"], sc["name"]


def test_nested_depth_extracted() -> None:
    fixture_html = (_PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    snap = snapshot_from_html(fixture_html)
    result = HANDLER.handle(snap)
    assert result.extracted["max_depth"] == 2
    assert result.actions[0].selector == "iframe#outer-frame"
    assert result.actions[1].selector == "iframe#inner-frame"
