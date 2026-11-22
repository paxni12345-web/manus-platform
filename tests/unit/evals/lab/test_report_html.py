"""Unit tests for evals/lab/report_html.py offline HTML generation."""

from __future__ import annotations

from pathlib import Path

from evals.lab.cost_quality_frontier import FrontierPoint
from evals.lab.report_html import (
    FailedExample,
    LabReportInput,
    write_lab_html_report,
)


def test_html_report_is_self_contained_and_offline(tmp_path: Path) -> None:
    payload = LabReportInput(
        title="Offline Matrix Report",
        suite="smoke",
        total_runs=10,
        pass_rate=0.8,
        total_cost_usd=0.12,
        frontier=[
            FrontierPoint(
                label="cfg-a",
                model="m1",
                cost_usd=0.02,
                quality_score=0.9,
                dominated=False,
            ),
            FrontierPoint(
                label="cfg-b",
                model="m2",
                cost_usd=0.05,
                quality_score=0.7,
                dominated=True,
                dominated_by="cfg-a",
            ),
        ],
        failures=[
            FailedExample(
                task_id="T05",
                model="m2",
                error="Missing expected JSON key",
                score=0.25,
            )
        ],
    )
    out = write_lab_html_report(payload, tmp_path / "report.html")
    content = out.read_text("utf-8")

    assert "<!DOCTYPE html>" in content
    assert "<svg" in content
    assert "cfg-a" in content
    assert "T05" in content
    assert "http://" not in content
    assert "https://" not in content
