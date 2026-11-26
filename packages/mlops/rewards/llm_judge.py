"""Model-based judge scoring responses against a versioned rubric with evidence."""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from packages.mlops.rewards.rubric_registry import Rubric, RubricCriterion


class JudgeBackend(Protocol):
    """Protocol for LLM or heuristic judge backends."""

    def score_criterion(
        self,
        prompt: str,
        response: str,
        criterion: RubricCriterion,
        evidence: Sequence[str],
    ) -> tuple[float, str]:
        """Return `(normalized_score_in_0_1, rationale)` for one criterion."""
        ...


@dataclass(frozen=True, slots=True)
class JudgeVerdict:
    """Structured rubric evaluation result with cited evidence."""

    rubric_id: str
    rubric_version: str
    total_score: float
    criterion_scores: dict[str, float]
    rationales: dict[str, str]
    evidence: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RepeatedJudgeSummary:
    """Stability summary across repeated evaluations of the same item."""

    mean_score: float
    std_dev: float
    verdicts: tuple[JudgeVerdict, ...]


class DeterministicHeuristicJudgeBackend:
    """Offline deterministic judge backend for unit tests and baseline checks."""

    def score_criterion(
        self,
        prompt: str,
        response: str,
        criterion: RubricCriterion,
        evidence: Sequence[str],
    ) -> tuple[float, str]:
        """Score based on keyword coverage and non-empty evidence."""
        del prompt
        text = f"{response}\n" + "\n".join(evidence)
        lowered = text.lower()
        if criterion.keywords:
            hits = sum(1 for kw in criterion.keywords if kw.lower() in lowered)
            score = hits / len(criterion.keywords)
            return round(score, 4), f"matched {hits}/{len(criterion.keywords)} keywords"
        score = (
            1.0 if response.strip() and evidence else (0.5 if response.strip() else 0.0)
        )
        return score, "heuristic completeness check"


class LLMJudge:
    """Evaluates candidate outputs against a Rubric using a JudgeBackend."""

    def __init__(self, backend: JudgeBackend | None = None) -> None:
        self._backend: JudgeBackend = backend or DeterministicHeuristicJudgeBackend()

    def evaluate(
        self,
        prompt: str,
        response: str,
        rubric: Rubric,
        evidence: Sequence[str] = (),
    ) -> JudgeVerdict:
        """Score a candidate response across all rubric criteria."""
        total_weight = sum(c.weight for c in rubric.criteria)
        weighted_sum = 0.0
        scores: dict[str, float] = {}
        rationales: dict[str, str] = {}
        for criterion in rubric.criteria:
            raw_score, rationale = self._backend.score_criterion(
                prompt, response, criterion, evidence
            )
            clamped = max(0.0, min(1.0, float(raw_score)))
            scores[criterion.name] = round(clamped, 6)
            rationales[criterion.name] = rationale
            weighted_sum += clamped * criterion.weight
        total = round(weighted_sum / total_weight, 6)
        return JudgeVerdict(
            rubric_id=rubric.rubric_id,
            rubric_version=rubric.version,
            total_score=total,
            criterion_scores=scores,
            rationales=rationales,
            evidence=tuple(evidence),
        )

    def evaluate_repeated(
        self,
        prompt: str,
        response: str,
        rubric: Rubric,
        evidence: Sequence[str] = (),
        *,
        repeats: int = 3,
    ) -> RepeatedJudgeSummary:
        """Run evaluation multiple times to measure score variance."""
        if repeats < 1:
            raise ValueError(f"repeats must be >= 1, got {repeats}")
        verdicts = tuple(
            self.evaluate(prompt, response, rubric, evidence) for _ in range(repeats)
        )
        scores = [v.total_score for v in verdicts]
        mean_score = round(statistics.mean(scores), 6)
        std_dev = round(statistics.pstdev(scores), 6)
        return RepeatedJudgeSummary(
            mean_score=mean_score,
            std_dev=std_dev,
            verdicts=verdicts,
        )
