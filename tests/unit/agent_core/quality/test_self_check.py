"""Unit tests for packages/agent_core/quality/self_check.py."""

from __future__ import annotations

import pytest

from packages.agent_core.quality.rubrics import QualityRubric
from packages.agent_core.quality.self_check import JudgeVerdict, SelfChecker


@pytest.mark.asyncio
async def test_self_check_revises_incomplete_output_up_to_limit() -> None:
    calls = 0

    async def judge(text: str, _rubric: QualityRubric) -> JudgeVerdict:
        nonlocal calls
        calls += 1
        if "citations" not in text:
            return JudgeVerdict(passed=False, feedback="Missing citations section")
        return JudgeVerdict(passed=True)

    async def revise(text: str, verdict: JudgeVerdict) -> str:
        return f"{text}\nAdded citations ({verdict.feedback})"

    outcome = await SelfChecker(max_revisions=2).run(
        "Draft report", mode_or_kind="research", judge=judge, revise=revise
    )
    assert outcome.passed is True
    assert outcome.revisions_used == 1
    assert calls == 2
