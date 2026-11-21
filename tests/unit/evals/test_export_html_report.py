"""Unit tests for evals/export_html_report.py."""

from __future__ import annotations

from pathlib import Path

from evals.export_html_report import export_html_report
from evals.report import TaskEvalResult, build_eval_report


def test_export_html_report_is_self_contained_offline(tmp_path: Path) -> None:
    """Exports a single-file HTML report with zero external http links."""
    rep = build_eval_report(
        [
            TaskEvalResult(
                task_id="E001",
                title="Thai Coffee Report",
                category="thai_i18n",
                passed=True,
                score=1.0,
                spent_usd=0.12,
                elapsed_seconds=2.5,
            )
        ]
    )
    out = export_html_report(rep, tmp_path / "report.html")
    content = out.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in content
    assert "E001" in content
    assert "Thai Coffee Report" in content
    assert "http://" not in content
    assert "https://" not in content
