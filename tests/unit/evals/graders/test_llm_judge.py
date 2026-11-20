"""Unit tests for evals/graders/llm_judge.py."""

from __future__ import annotations

import json
from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.llm_judge import LlmJudgeGrader
from packages.llm import MockProvider


async def test_llm_judge_passes_with_mock_provider_json(tmp_path: Path) -> None:
    """Grades workspace artifact offline using MockProvider JSON rubric output."""
    (tmp_path / "summary.md").write_text(
        "# Monthly Totals\nJan: $500\n", encoding="utf-8"
    )
    mock = MockProvider(
        [
            '```json\n{"passed": true, "score": 0.92, '
            '"notes": "Accurate monthly totals"}\n```'
        ]
    )
    grader = LlmJudgeGrader(llm_client=mock)
    ctx = EvalTargetContext(task_id="T02", workspace_dir=tmp_path)

    res = await grader.grade(
        ctx, {"target": "summary.md", "rubric": "Verify monthly totals match CSV."}
    )
    assert res.passed is True
    assert res.score == 0.92
    assert "Accurate monthly totals" in res.notes
    assert len(mock.calls) == 1
    assert "Verify monthly totals match CSV." in mock.calls[0].model_dump_json()


async def test_llm_judge_enforces_min_score_and_handles_missing_backend(
    tmp_path: Path,
) -> None:
    """Rejects scores below min_score and fails cleanly without configured backend."""
    (tmp_path / "news.md").write_text("Stub news", encoding="utf-8")
    ctx_no_backend = EvalTargetContext(task_id="T03", workspace_dir=tmp_path)
    no_backend = await LlmJudgeGrader().grade(
        ctx_no_backend, {"target": "news.md", "rubric": "Must include 5 items"}
    )
    assert no_backend.passed is False
    assert "No llm_client or llm_provider" in no_backend.notes

    low_mock = MockProvider(
        [json.dumps({"passed": True, "score": 0.5, "notes": "Only 2 items"})]
    )
    ctx = EvalTargetContext(
        task_id="T03", workspace_dir=tmp_path, extra={"llm_provider": low_mock}
    )
    low_res = await LlmJudgeGrader().grade(
        ctx, {"target": "news.md", "rubric": "Must include 5 items", "min_score": 0.7}
    )
    assert low_res.passed is False
    assert low_res.score == 0.5
