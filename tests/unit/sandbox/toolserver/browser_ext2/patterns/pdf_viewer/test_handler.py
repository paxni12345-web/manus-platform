"""Unit tests for pdf_viewer pattern handler."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PatternHandler,
    snapshot_from_html,
)
from packages.sandbox.toolserver.browser_ext2.patterns.pdf_viewer.handler import (
    HANDLER,
    PdfViewerHandler,
)

_DIR = (
    Path(__file__).resolve().parents[7]
    / "packages/sandbox/toolserver/browser_ext2/patterns/pdf_viewer"
)


def _load_fixture() -> str:
    return (_DIR / "fixture.html").read_text(encoding="utf-8")


def _load_scenarios() -> dict[str, object]:
    data = yaml.safe_load((_DIR / "scenarios.yaml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_protocol_conformance() -> None:
    assert isinstance(HANDLER, PatternHandler)
    assert isinstance(PdfViewerHandler(), PatternHandler)
    assert HANDLER.pattern_id == "pdf_viewer"


def test_detect_and_handle_fixture() -> None:
    snap = snapshot_from_html(_load_fixture())
    assert HANDLER.detect(snap) is True
    result = HANDLER.handle(snap)
    assert result.detected is True
    assert result.succeeded is True
    assert result.requires_handoff is False
    assert result.extracted["pdf_url"] == "/docs/q1-report.pdf"
    assert result.extracted["current_page"] == 1
    assert result.extracted["total_pages"] == 5
    assert result.actions[0].kind == "click"
    assert result.actions[0].selector == "#pdf-next"


def test_verify_page_advance() -> None:
    before = snapshot_from_html(_load_fixture())
    scenarios = _load_scenarios()
    scenario_list = scenarios["scenarios"]
    assert isinstance(scenario_list, list)
    after = snapshot_from_html(str(scenario_list[1]["after_html"]))
    assert HANDLER.verify(before, after) is True
    assert HANDLER.verify(before, before) is False


def test_negative_and_zero_attempts() -> None:
    plain = snapshot_from_html("<html><body><p>Not a PDF</p></body></html>")
    assert HANDLER.detect(plain) is False
    assert HANDLER.handle(plain).succeeded is False

    pdf_snap = snapshot_from_html(_load_fixture())
    res_zero = HANDLER.handle(pdf_snap, max_attempts=0)
    assert res_zero.detected is True
    assert res_zero.succeeded is False
    assert res_zero.attempts == 0
