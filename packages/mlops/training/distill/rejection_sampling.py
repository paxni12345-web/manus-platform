"""Rejection sampling: generate/evaluate candidates and retain only verified ones."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RejectionSampleResult:
    """Filtered candidates that passed the deterministic verifier."""

    prompt: str
    accepted: tuple[str, ...]
    total_candidates: int
    rejected_count: int


def rejection_sample(
    prompt: str,
    candidates: Sequence[str],
    verifier: Callable[[str], bool],
) -> RejectionSampleResult:
    """Keep only candidates for which `verifier(candidate)` returns True."""
    accepted = tuple(c for c in candidates if verifier(c))
    total = len(candidates)
    return RejectionSampleResult(
        prompt=prompt,
        accepted=accepted,
        total_candidates=total,
        rejected_count=total - len(accepted),
    )
