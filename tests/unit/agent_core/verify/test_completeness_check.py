"""Unit tests for completeness_check."""

from __future__ import annotations

from packages.agent_core.verify.completeness_check import (
    SubRequirement,
    check_completeness,
)
from packages.contracts.verify import CheckOutcome


def test_completeness_all_covered() -> None:
    reqs = [
        SubRequirement(
            id="r1",
            description="Include Q1 revenue summary",
            keywords=["revenue", "Q1"],
            required_deliverable="summary.md",
        ),
        SubRequirement(
            id="r2",
            description="สรุปความเสี่ยงภาษาไทย",
            keywords=["ความเสี่ยง"],
        ),
    ]
    report = "Q1 revenue grew 15%. ความเสี่ยงหลักคืออัตราแลกเปลี่ยน"
    matrix, result = check_completeness(reqs, report, deliverables=["out/summary.md"])
    assert result.outcome == CheckOutcome.pass_
    assert matrix.covered_count == 2
    assert matrix.missing_ids == []
    assert matrix.coverage_ratio == 1.0


def test_completeness_flags_missing_deliverable_and_topic() -> None:
    reqs = [
        SubRequirement(
            id="r1",
            description="Provide CSV export",
            keywords=["export"],
            required_deliverable="data.csv",
            required=True,
        ),
        SubRequirement(
            id="r2",
            description="Mention budget forecast",
            keywords=["budget", "forecast"],
            required=True,
        ),
    ]
    matrix, result = check_completeness(
        reqs, "Here is the export overview.", deliverables=["report.md"]
    )
    assert result.outcome == CheckOutcome.fail
    assert set(matrix.missing_ids) == {"r1", "r2"}
    assert "r1" in result.reason
    assert "r2" in result.reason
