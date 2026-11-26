"""Unit tests for LLMJudge consistency and low variance."""

from __future__ import annotations

import pytest

from packages.mlops.rewards.llm_judge import LLMJudge
from packages.mlops.rewards.rubric_registry import Rubric, RubricCriterion


@pytest.mark.unit
def test_llm_judge_low_variance_on_repeated_test_set() -> None:
    rubric = Rubric(
        rubric_id="rub_code_v1",
        task_type="code_fix",
        version="1.0.0",
        criteria=(
            RubricCriterion(
                name="tests_pass",
                description="Mentions passing tests and root cause",
                weight=2.0,
                keywords=("pytest", "root cause", "fixed"),
            ),
            RubricCriterion(
                name="clarity",
                description="Includes clear summary",
                weight=1.0,
                keywords=("summary",),
            ),
        ),
    )
    judge = LLMJudge()
    summary = judge.evaluate_repeated(
        prompt="Fix the parser bug",
        response="Summary: Fixed the root cause in parser.",
        rubric=rubric,
        evidence=("pytest passed 12/12",),
        repeats=5,
    )
    assert summary.mean_score == 1.0
    assert summary.std_dev <= 0.01
    assert len(summary.verdicts) == 5
    assert summary.verdicts[0].evidence == ("pytest passed 12/12",)
