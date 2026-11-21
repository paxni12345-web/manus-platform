"""Unit tests for evals/graders/sql_result_check.py."""

from __future__ import annotations

import json
from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.sql_result_check import SqlResultCheckGrader


async def test_sql_result_check_matches_unordered_and_detects_mismatch(
    tmp_path: Path,
) -> None:
    """Matches expected rows regardless of order when ordered=False."""
    out = tmp_path / "sql.json"
    out.write_text(
        json.dumps(
            [{"city": "Chiang Mai", "total": 200}, {"city": "Bangkok", "total": 500}]
        ),
        encoding="utf-8",
    )
    ctx = EvalTargetContext(task_id="E049", workspace_dir=tmp_path)
    grader = SqlResultCheckGrader()
    expected = [{"city": "Bangkok", "total": 500}, {"city": "Chiang Mai", "total": 200}]

    ok = await grader.grade(ctx, {"path": "sql.json", "expected_rows": expected})
    assert ok.passed is True

    bad = await grader.grade(
        ctx, {"path": "sql.json", "expected_rows": expected, "ordered": True}
    )
    assert bad.passed is False
