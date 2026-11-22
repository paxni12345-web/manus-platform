from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.keyboard_shortcut_app import (
    handler as _handler_mod,
)

HANDLER = _handler_mod.HANDLER

REPO_ROOT = Path(__file__).resolve().parents[7]
PATTERN_DIR = (
    REPO_ROOT
    / "packages/sandbox/toolserver/browser_ext2/patterns/keyboard_shortcut_app"
)


def _load_scenarios() -> list[dict[str, Any]]:
    data = yaml.safe_load((PATTERN_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    return list(data["scenarios"])


@pytest.mark.unit
def test_protocol_and_fixture() -> None:
    assert isinstance(HANDLER, PatternHandler)
    html = (PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    res = HANDLER.handle(snapshot_from_html(html))
    assert res.detected is True
    assert res.succeeded is True
    assert res.actions[0].kind == "press_key"
    assert res.actions[0].value == "Control+k"


@pytest.mark.unit
def test_scenarios_yaml() -> None:
    fixture_html = (PATTERN_DIR / "fixture.html").read_text(encoding="utf-8")
    for scenario in _load_scenarios():
        expected = scenario["expected"]
        if "before_file" in scenario:
            assert (
                HANDLER.verify(
                    snapshot_from_html(fixture_html),
                    snapshot_from_html(scenario["after_html"]),
                )
                is expected["verified"]
            )
            continue
        raw_html = fixture_html if "html_file" in scenario else str(scenario["html"])
        res = HANDLER.handle(snapshot_from_html(raw_html))
        assert res.detected is expected["detected"]
        assert res.succeeded is expected["succeeded"]
