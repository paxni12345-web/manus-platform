"""Step-level process reward evaluating tool appropriateness and redundancy."""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TrajectoryStep:
    """Single tool-use step in an agent trajectory."""

    step_index: int
    tool_name: str
    args_signature: str
    succeeded: bool = True


@dataclass(frozen=True, slots=True)
class ProcessRewardResult:
    """Step-level and aggregate process reward summary."""

    score: float
    step_scores: tuple[float, ...]
    redundant_steps: tuple[int, ...]
    inappropriate_tools: tuple[int, ...]


def score_process(
    steps: Sequence[TrajectoryStep],
    *,
    allowed_tools: AbstractSet[str] | None = None,
) -> ProcessRewardResult:
    """Score each step for tool appropriateness, success, and non-redundancy."""
    if not steps:
        return ProcessRewardResult(
            score=1.0,
            step_scores=(),
            redundant_steps=(),
            inappropriate_tools=(),
        )
    seen_calls: set[tuple[str, str]] = set()
    step_scores: list[float] = []
    redundant: list[int] = []
    inappropriate: list[int] = []

    for step in steps:
        if allowed_tools is not None and step.tool_name not in allowed_tools:
            inappropriate.append(step.step_index)
            step_scores.append(0.0)
            continue
        call_key = (step.tool_name, step.args_signature)
        if call_key in seen_calls:
            redundant.append(step.step_index)
            step_scores.append(0.25 if step.succeeded else 0.0)
            continue
        seen_calls.add(call_key)
        step_scores.append(1.0 if step.succeeded else 0.4)

    mean_score = round(sum(step_scores) / len(step_scores), 6)
    return ProcessRewardResult(
        score=mean_score,
        step_scores=tuple(step_scores),
        redundant_steps=tuple(redundant),
        inappropriate_tools=tuple(inappropriate),
    )
