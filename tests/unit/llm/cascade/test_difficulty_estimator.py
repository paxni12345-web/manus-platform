"""Unit tests for DifficultyEstimator."""

from __future__ import annotations

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.contracts.tool import ToolSpec
from packages.llm.cascade.difficulty_estimator import (
    DifficultyEstimator,
    DifficultyLevel,
)


def _make_req(text: str, num_tools: int = 0) -> LLMRequest:
    tools = [
        ToolSpec(name=f"tool_{i}", description="desc", json_schema={"type": "object"})
        for i in range(num_tools)
    ]
    return LLMRequest(
        model="m1",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
        tools=tools,
    )


def test_difficulty_levels_match_expected_tiers() -> None:
    est = DifficultyEstimator()

    simple = est.estimate(
        _make_req("Summarize this short note."), step_kind="summarize"
    )
    assert simple.level == DifficultyLevel.low

    medium = est.estimate(_make_req("x " * 1000, num_tools=2), step_kind="act")
    assert medium.level in {DifficultyLevel.medium, DifficultyLevel.high}

    hard = est.estimate(
        _make_req("x " * 3500, num_tools=6),
        step_kind="plan",
        prior_failures=1,
    )
    assert hard.level in {DifficultyLevel.high, DifficultyLevel.critical}

    critical = est.estimate(
        _make_req("x " * 12000, num_tools=6),
        step_kind="plan",
        prior_failures=2,
    )
    assert critical.level == DifficultyLevel.critical
