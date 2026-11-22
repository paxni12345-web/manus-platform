"""Unit tests for cookie_banner pattern handler."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.cookie_banner.handler import (
    HANDLER,
    CookieBannerHandler,
)

_PATTERN_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/cookie_banner"
)


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert HANDLER.pattern_id == "cookie_banner"


def test_scenarios_yaml() -> None:
    data: dict[str, Any] = yaml.safe_load(
        (_PATTERN_DIR / "scenarios.yaml").read_text(encoding="utf-8")
    )
    fixture_html = (_PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    handler = CookieBannerHandler()

    for sc in data["scenarios"]:
        raw_html = fixture_html if sc.get("use_fixture") else sc["html"]
        snap = snapshot_from_html(raw_html)
        assert handler.detect(snap) is sc["expected_detected"], sc["name"]

        result = handler.handle(snap)
        assert result.detected is sc["expected_detected"], sc["name"]
        assert result.succeeded is sc["expected_succeeded"], sc["name"]
        assert result.requires_handoff is sc["expected_handoff"], sc["name"]

        if "expected_selector" in sc:
            assert len(result.actions) == 1
            assert result.actions[0].selector == sc["expected_selector"]
            assert "accept" not in result.actions[0].value.lower()

        if "after_html" in sc:
            after = snapshot_from_html(sc["after_html"])
            assert handler.verify(snap, after) is sc["expected_verified"], sc["name"]


def test_never_clicks_agree_or_subscribe() -> None:
    html = """
    <div id="cookie-popup">
      <button id="agree">I Agree</button>
      <button id="sub">Subscribe</button>
    </div>
    """
    snap = snapshot_from_html(html)
    result = HANDLER.handle(snap)
    assert result.detected is True
    assert result.succeeded is False
    assert result.requires_handoff is True
    assert result.actions == ()


def test_verify_false_when_banner_still_visible() -> None:
    fixture_html = (_PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    before = snapshot_from_html(fixture_html)
    after = snapshot_from_html(fixture_html)
    assert HANDLER.verify(before, after) is False
