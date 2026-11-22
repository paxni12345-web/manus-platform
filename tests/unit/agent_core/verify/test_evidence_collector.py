"""Unit tests for EvidenceCollector path_guard, scrubbing, and sufficiency."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.evidence_collector import EvidenceCollector
from packages.contracts.errors import AppError
from packages.contracts.verify import CheckOutcome, CriteriaItem


def test_collect_file_scrubs_secrets_and_bounds_size(tmp_path: Path) -> None:
    target = tmp_path / "output.txt"
    secret = "sk-ant-secretvalue1234567890"
    target.write_text(f"token={secret}\n" + ("A" * 200), encoding="utf-8")

    collector = EvidenceCollector(max_snippet_chars=60, max_file_bytes=500)
    ref = collector.collect_file("output.txt", tmp_path)

    assert ref.kind == "file"
    assert ref.path == "output.txt"
    assert secret not in ref.snippet
    assert len(ref.snippet) <= 60
    assert ref.truncated is True
    assert len(ref.sha256) == 64


def test_collect_file_blocks_path_traversal(tmp_path: Path) -> None:
    collector = EvidenceCollector()
    with pytest.raises(AppError):
        collector.collect_file("../etc/passwd", tmp_path)


def test_collect_tool_output_and_citation_scrub_and_bound() -> None:
    collector = EvidenceCollector(max_snippet_chars=50)
    tool_ref = collector.collect_tool_output(
        "pytest",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def\n" + ("x" * 100),
    )
    assert tool_ref.kind == "tool_output"
    assert "eyJhbGciOiJIUzI1NiJ9" not in tool_ref.snippet
    assert tool_ref.truncated is True

    cite_ref = collector.collect_citation(
        "https://example.com/report",
        "api_key=supersecret12345 valid finding",
    )
    assert cite_ref.kind == "citation"
    assert cite_ref.source_url == "https://example.com/report"
    assert "supersecret12345" not in cite_ref.snippet


def test_evaluate_sufficiency_missing_evidence_yields_uncertain_never_pass() -> None:
    criterion = CriteriaItem(
        id="c1",
        text="Report exists",
        checker="file_exists",
        params={"path": "report.md"},
    )
    missing = EvidenceCollector.evaluate_sufficiency(criterion, [])
    assert missing is not None
    assert missing.outcome == CheckOutcome.uncertain

    collector = EvidenceCollector()
    wrong_ref = collector.collect_tool_output("echo", "hello")
    wrong_path = EvidenceCollector.evaluate_sufficiency(criterion, [wrong_ref])
    assert wrong_path is not None
    assert wrong_path.outcome == CheckOutcome.uncertain
