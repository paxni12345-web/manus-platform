"""DPO/preference pair builder from feedback, approvals, and repeated runs."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PreferenceSource(StrEnum):
    """Origin signal establishing chosen vs rejected ordering."""

    explicit_feedback = "explicit_feedback"
    approval_decision = "approval_decision"
    rerun_outcome = "rerun_outcome"


@dataclass(frozen=True, slots=True)
class PreferenceCandidate:
    """Two responses for the same prompt with objective preference signals."""

    prompt_id: str
    prompt: str
    response_a: str
    response_b: str
    score_a: float
    score_b: float
    approved_a: bool | None = None
    approved_b: bool | None = None
    source: PreferenceSource = PreferenceSource.explicit_feedback


@dataclass(frozen=True, slots=True)
class PreferencePair:
    """Ordered preference pair with explicit margin and provenance."""

    prompt_id: str
    prompt: str
    chosen: str
    rejected: str
    source: PreferenceSource
    margin: float


class PreferenceBuilder:
    """Constructs chosen/rejected pairs with deterministic non-swapping rules."""

    def __init__(self, *, min_margin: float = 0.1) -> None:
        self._min_margin = min_margin

    def build(
        self, candidates: tuple[PreferenceCandidate, ...]
    ) -> tuple[PreferencePair, ...]:
        """Build pairs only when a clear winner exists; never swap sides arbitrarily."""
        pairs: list[PreferencePair] = []
        for cand in candidates:
            pair = self._resolve_pair(cand)
            if pair is not None:
                pairs.append(pair)
        return tuple(pairs)

    def _resolve_pair(self, cand: PreferenceCandidate) -> PreferencePair | None:
        if cand.approved_a is True and cand.approved_b is False:
            return PreferencePair(
                prompt_id=cand.prompt_id,
                prompt=cand.prompt,
                chosen=cand.response_a,
                rejected=cand.response_b,
                source=cand.source,
                margin=max(0.0, cand.score_a - cand.score_b),
            )
        if cand.approved_b is True and cand.approved_a is False:
            return PreferencePair(
                prompt_id=cand.prompt_id,
                prompt=cand.prompt,
                chosen=cand.response_b,
                rejected=cand.response_a,
                source=cand.source,
                margin=max(0.0, cand.score_b - cand.score_a),
            )

        diff = cand.score_a - cand.score_b
        if abs(diff) < self._min_margin:
            return None
        if diff > 0:
            return PreferencePair(
                prompt_id=cand.prompt_id,
                prompt=cand.prompt,
                chosen=cand.response_a,
                rejected=cand.response_b,
                source=cand.source,
                margin=diff,
            )
        return PreferencePair(
            prompt_id=cand.prompt_id,
            prompt=cand.prompt,
            chosen=cand.response_b,
            rejected=cand.response_a,
            source=cand.source,
            margin=-diff,
        )
