"""Unit tests for drag_drop pattern handler."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.drag_drop.handler import (
    HANDLER,
    DragDropHandler,
)

_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/drag_drop"
)


def _load_fixture() -> str:
    return (_DIR / "fixture.html").read_text(encoding="utf-8")


def _load_scenarios() -> dict[str, object]:
    data = yaml.safe_load((_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert isinstance(DragDropHandler(), PatternHandler)
    assert HANDLER.pattern_id == "drag_drop"


def test_detect_and_handle_fixture() -> None:
    snap = snapshot_from_html(_load_fixture())
    assert HANDLER.detect(snap) is True
    result = HANDLER.handle(snap)
    assert result.detected is True
    assert result.succeeded is True
    assert result.requires_handoff is False
    assert result.extracted["source_selector"] == "#card-1"
    assert result.extracted["target_selector"] == "#col-done"
    assert result.actions[0].kind == "drag_and_drop"
    assert result.actions[0].selector == "#card-1"
    assert result.actions[0].value == "#col-done"


def test_verify_card_moved() -> None:
    before = snapshot_from_html(_load_fixture())
    scenarios = _load_scenarios()
    scenario_list = scenarios["scenarios"]
    assert isinstance(scenario_list, list)
    after = snapshot_from_html(str(scenario_list[1]["after_html"]))
    assert HANDLER.verify(before, after) is True
    assert HANDLER.verify(before, before) is False


def test_negative_and_zero_attempts() -> None:
    plain = snapshot_from_html("<html><body><div>No drag</div></body></html>")
    assert HANDLER.detect(plain) is False
    assert HANDLER.handle(plain).succeeded is False

    dd_snap = snapshot_from_html(_load_fixture())
    res_zero = HANDLER.handle(dd_snap, max_attempts=0)
    assert res_zero.detected is True
    assert res_zero.succeeded is False
    assert res_zero.attempts == 0
