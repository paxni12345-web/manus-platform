"""Unit tests for evidence-based GoalChecker."""

from __future__ import annotations

from pathlib import Path

from packages.gui_agent.planner.goal_checker import GoalChecker, GoalCriterion


def test_does_not_declare_success_without_observed_evidence(tmp_path: Path) -> None:
    checker = GoalChecker()
    output_file = tmp_path / "export.pdf"

    criterion = GoalCriterion(
        required_ocr_substrings=("Export complete",),
        required_a11y_names=("Done",),
        required_files=(output_file,),
    )

    missing_res = checker.check(
        criterion, ocr_text="Exporting...", a11y_names=("Cancel",)
    )
    assert missing_res.achieved is False
    assert len(missing_res.missing_evidence) == 3

    output_file.write_bytes(b"%PDF-1.4")
    achieved_res = checker.check(
        criterion, ocr_text="Export complete!", a11y_names=("Done",)
    )
    assert achieved_res.achieved is True
    assert achieved_res.missing_evidence == ()
