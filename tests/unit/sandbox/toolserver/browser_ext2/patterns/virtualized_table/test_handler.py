"""Unit tests for virtualized_table pattern handler."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.virtualized_table import (
    handler as _mod,
)

HANDLER = _mod.HANDLER
VirtualizedTableHandler = _mod.VirtualizedTableHandler

_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/virtualized_table"
)


def _load_fixture() -> str:
    return (_DIR / "fixture.html").read_text(encoding="utf-8")


def _load_scenarios() -> dict[str, object]:
    data = yaml.safe_load((_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert isinstance(VirtualizedTableHandler(), PatternHandler)
    assert HANDLER.pattern_id == "virtualized_table"


def test_detect_and_handle_fixture() -> None:
    snap = snapshot_from_html(_load_fixture())
    assert HANDLER.detect(snap) is True
    result = HANDLER.handle(snap)
    assert result.detected is True
    assert result.succeeded is True
    assert result.requires_handoff is False
    assert result.extracted["total_rows"] == 500
    assert result.extracted["visible_row_count"] == 2
    assert result.extracted["headers"] == ["ID", "Event", "Status"]
    assert any(
        a.kind == "scroll" and a.selector == "#grid-viewport" for a in result.actions
    )


def test_verify_window_shift() -> None:
    before = snapshot_from_html(_load_fixture())
    scenarios = _load_scenarios()
    scenario_list = scenarios["scenarios"]
    assert isinstance(scenario_list, list)
    after = snapshot_from_html(str(scenario_list[1]["after_html"]))
    assert HANDLER.verify(before, after) is True
    assert HANDLER.verify(before, before) is False


def test_negative_and_zero_attempts() -> None:
    plain = snapshot_from_html(
        "<html><body><table><tr><td>1</td></tr></table></body></html>"
    )
    assert HANDLER.detect(plain) is False
    assert HANDLER.handle(plain).succeeded is False

    grid_snap = snapshot_from_html(_load_fixture())
    res_zero = HANDLER.handle(grid_snap, max_attempts=0)
    assert res_zero.detected is True
    assert res_zero.succeeded is False
    assert res_zero.attempts == 0
