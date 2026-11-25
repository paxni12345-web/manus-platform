"""Skill evaluation harness comparing task outcomes with vs without a skill.

Callers: Skill authoring benchmarks and regression tests.
Constraints: Pure Python, runner-injected for deterministic testing; <= 300 LOC.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class EvalTask:
    """Benchmark task with expected keyword assertions."""

    task_id: str
    prompt: str
    expected_keywords: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EvalComparison:
    """Before/after score comparison for a single EvalTask."""

    task_id: str
    baseline_score: float
    skill_score: float
    delta: float


@dataclass(frozen=True, slots=True)
class EvalReport:
    """Aggregated baseline vs skill-assisted evaluation report."""

    comparisons: list[EvalComparison] = field(default_factory=list)
    mean_baseline: float = 0.0
    mean_with_skill: float = 0.0
    mean_delta: float = 0.0


RunnerFn = Callable[[str, str | None], str]


def _score_output(output: str, expected_keywords: Sequence[str]) -> float:
    if not expected_keywords:
        return 1.0
    low = output.lower()
    hits = sum(1 for kw in expected_keywords if kw.lower() in low)
    return hits / len(expected_keywords)


def evaluate_skill(
    tasks: Sequence[EvalTask],
    runner: RunnerFn,
    skill_body: str,
) -> EvalReport:
    """Run each task without and with skill_body, returning score deltas."""
    comparisons: list[EvalComparison] = []
    for task in tasks:
        base_out = runner(task.prompt, None)
        skill_out = runner(task.prompt, skill_body)
        base_score = _score_output(base_out, task.expected_keywords)
        skill_score = _score_output(skill_out, task.expected_keywords)
        comparisons.append(
            EvalComparison(
                task_id=task.task_id,
                baseline_score=base_score,
                skill_score=skill_score,
                delta=skill_score - base_score,
            )
        )

    n = len(comparisons)
    if n == 0:
        return EvalReport()
    mean_base = sum(c.baseline_score for c in comparisons) / n
    mean_skill = sum(c.skill_score for c in comparisons) / n
    return EvalReport(
        comparisons=comparisons,
        mean_baseline=mean_base,
        mean_with_skill=mean_skill,
        mean_delta=mean_skill - mean_base,
    )


__all__ = [
    "EvalComparison",
    "EvalReport",
    "EvalTask",
    "RunnerFn",
    "evaluate_skill",
]
