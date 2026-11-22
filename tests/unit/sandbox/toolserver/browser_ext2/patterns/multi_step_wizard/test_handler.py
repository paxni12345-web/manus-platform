"""Unit tests for multi_step_wizard pattern handler."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.multi_step_wizard import (
    handler as _mod,
)

HANDLER = _mod.HANDLER
MultiStepWizardHandler = _mod.MultiStepWizardHandler

_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/multi_step_wizard"
)


def _load_fixture() -> str:
    return (_DIR / "fixture.html").read_text(encoding="utf-8")


def _load_scenarios() -> dict[str, object]:
    data = yaml.safe_load((_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert isinstance(MultiStepWizardHandler(), PatternHandler)
    assert HANDLER.pattern_id == "multi_step_wizard"


def test_detect_and_handle_fixture() -> None:
    snap = snapshot_from_html(_load_fixture())
    assert HANDLER.detect(snap) is True
    result = HANDLER.handle(snap)
    assert result.detected is True
    assert result.succeeded is True
    assert result.requires_handoff is False
    assert result.extracted["current_step"] == 1
    assert result.extracted["total_steps"] == 3
    assert any(a.kind == "click" and a.selector == "#btn-next" for a in result.actions)


def test_verify_step_progression_and_completion() -> None:
    before = snapshot_from_html(_load_fixture())
    scenarios = _load_scenarios()
    scenario_list = scenarios["scenarios"]
    assert isinstance(scenario_list, list)
    progressed_html = str(scenario_list[1]["after_html"])
    after = snapshot_from_html(progressed_html)
    assert HANDLER.verify(before, after) is True

    done = snapshot_from_html(
        "<html><body><h1>Thank you, submitted!</h1></body></html>"
    )
    assert HANDLER.verify(before, done) is True
    assert HANDLER.verify(before, before) is False


def test_negative_and_zero_attempts() -> None:
    plain = snapshot_from_html("<html><body><p>Plain article</p></body></html>")
    assert HANDLER.detect(plain) is False
    res_plain = HANDLER.handle(plain)
    assert res_plain.detected is False
    assert res_plain.succeeded is False

    wizard = snapshot_from_html(_load_fixture())
    res_zero = HANDLER.handle(wizard, max_attempts=0)
    assert res_zero.detected is True
    assert res_zero.succeeded is False
    assert res_zero.attempts == 0
