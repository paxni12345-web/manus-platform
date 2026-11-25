"""Decay and auto-deactivation for stale or degrading learned artifacts.

Callers: learning_worker, lesson_ranker.
Constraints: Disables proposals whose eval_delta drops or remain unused; <= 300 LOC.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from packages.contracts.common import utc_now
from packages.contracts.learning import LearningProposal, LearningProposalStatus

_ACTIVE_STATUSES = {
    LearningProposalStatus.active_user,
    LearningProposalStatus.active_team,
    LearningProposalStatus.active_global,
}


def compute_decay_weight(
    *,
    base_weight: float,
    days_unused: int,
    recent_eval_delta: float,
    half_life_days: float = 30.0,
) -> float:
    """Compute decayed weight in [0.0, 1.0] based on staleness and performance."""
    if base_weight <= 0.0:
        return 0.0
    age_factor = float(0.5 ** (max(0, days_unused) / max(1.0, half_life_days)))
    perf_factor = (
        1.0 if recent_eval_delta >= 0.0 else max(0.0, 1.0 + recent_eval_delta * 2.0)
    )
    return float(round(max(0.0, min(1.0, base_weight * age_factor * perf_factor)), 6))


def apply_decay(
    proposal: LearningProposal,
    *,
    last_used_at: datetime | None = None,
    recent_eval_delta: float | None = None,
    max_idle_days: int = 60,
    min_eval_delta: float = -0.05,
    now: datetime | None = None,
) -> LearningProposal:
    """Mark an active proposal as `decayed` if idle too long or performance dropped."""
    if proposal.status not in _ACTIVE_STATUSES:
        return proposal

    current_time = now or utc_now()
    delta = recent_eval_delta if recent_eval_delta is not None else proposal.eval_delta
    if delta < min_eval_delta:
        return proposal.model_copy(
            update={"status": LearningProposalStatus.decayed, "eval_delta": delta}
        )

    if last_used_at is not None and (current_time - last_used_at) > timedelta(
        days=max_idle_days
    ):
        return proposal.model_copy(update={"status": LearningProposalStatus.decayed})

    return proposal


__all__ = ["apply_decay", "compute_decay_weight"]
