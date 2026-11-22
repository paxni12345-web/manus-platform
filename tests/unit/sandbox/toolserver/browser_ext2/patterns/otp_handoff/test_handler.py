from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.otp_handoff.handler import (
    HANDLER,
    OtpHandoffHandler,
)

REPO_ROOT = Path(__file__).resolve().parents[7]
PATTERN_DIR = (
    REPO_ROOT / "packages/sandbox/toolserver/browser_ext2/patterns/otp_handoff"
)


def _load_scenarios() -> list[dict[str, Any]]:
    data = yaml.safe_load((PATTERN_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    return list(data["scenarios"])


@pytest.mark.unit
def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert HANDLER.pattern_id == "otp_handoff"


@pytest.mark.unit
def test_fixture_requires_handoff_and_bounded_attempts() -> None:
    html = (PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    snap = snapshot_from_html(html)
    handler = OtpHandoffHandler()
    assert handler.detect(snap) is True
    result = handler.handle(snap, max_attempts=2)
    assert result.detected is True
    assert result.requires_handoff is True
    assert result.succeeded is False
    assert result.handoff_reason
    assert result.actions == ()
    assert 1 <= result.attempts <= 2


@pytest.mark.unit
def test_invalid_max_attempts_raises() -> None:
    snap = snapshot_from_html("<html><body></body></html>")
    with pytest.raises(ValueError, match="max_attempts"):
        HANDLER.handle(snap, max_attempts=0)


@pytest.mark.unit
def test_scenarios_yaml() -> None:
    fixture_html = (PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    for scenario in _load_scenarios():
        expected = scenario["expected"]
        if "before_file" in scenario:
            before = snapshot_from_html(fixture_html)
            after = snapshot_from_html(scenario["after_html"])
            assert HANDLER.verify(before, after) is expected["verified"]
            continue
        raw_html = fixture_html if "html_file" in scenario else str(scenario["html"])
        res = HANDLER.handle(snapshot_from_html(raw_html))
        assert res.detected is expected["detected"]
        assert res.succeeded is expected["succeeded"]
        assert res.requires_handoff is expected["requires_handoff"]
