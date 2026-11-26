"""Configurable quality filter with per-criterion rejection reporting."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class QualityCriteria:
    """Thresholds for filtering dataset examples."""

    min_length: int = 10
    max_length: int = 32000
    allowed_languages: frozenset[str] = field(
        default_factory=lambda: frozenset({"th", "en"})
    )
    require_complete: bool = True
    min_judge_score: float = 0.7


@dataclass(frozen=True, slots=True)
class QualityCandidate[T]:
    """Item paired with quality metadata for filtering."""

    item: T
    text: str
    language: str
    is_complete: bool
    judge_score: float


@dataclass(frozen=True, slots=True)
class QualityReport[T]:
    """Kept items and breakdown of why rejected items were dropped."""

    kept: tuple[T, ...]
    total_input: int
    rejected_counts: dict[str, int]


class QualityFilter:
    """Filters candidates by length, language, completeness, and judge score."""

    def __init__(self, criteria: QualityCriteria | None = None) -> None:
        self._criteria = criteria or QualityCriteria()

    def filter[T](
        self, candidates: tuple[QualityCandidate[T], ...]
    ) -> QualityReport[T]:
        """Apply quality criteria and return kept items plus rejection counts."""
        kept: list[T] = []
        reasons: dict[str, int] = {}

        for cand in candidates:
            reason = self._check(cand)
            if reason is None:
                kept.append(cand.item)
            else:
                reasons[reason] = reasons.get(reason, 0) + 1

        return QualityReport(
            kept=tuple(kept),
            total_input=len(candidates),
            rejected_counts=reasons,
        )

    def _check[T](self, cand: QualityCandidate[T]) -> str | None:
        length = len(cand.text.strip())
        if length < self._criteria.min_length:
            return "too_short"
        if length > self._criteria.max_length:
            return "too_long"
        if cand.language.lower() not in self._criteria.allowed_languages:
            return "unsupported_language"
        if self._criteria.require_complete and not cand.is_complete:
            return "incomplete"
        if cand.judge_score < self._criteria.min_judge_score:
            return "low_judge_score"
        return None
