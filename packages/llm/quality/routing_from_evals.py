"""Eval-driven routing policy updater requiring explicit approval before activation.

Callers: Quality ops, router config manager, and unit tests.
Constraints: Never auto-applies unapproved or under-sampled routing changes.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from packages.llm.quality.model_scoreboard import ModelScoreboard


@dataclass(frozen=True, slots=True)
class RoutingPolicyProposal:
    """Proposed primary model change for a task_type awaiting approval."""

    proposal_id: str
    task_type: str
    current_model: str | None
    recommended_model: str
    score_delta: float
    sample_count: int
    approved: bool = False


class EvalRoutingUpdater:
    """Generates and gates routing policy updates from ModelScoreboard."""

    def __init__(
        self,
        scoreboard: ModelScoreboard,
        *,
        min_samples: int = 10,
        min_improvement: float = 0.05,
    ) -> None:
        self._scoreboard = scoreboard
        self._min_samples = min_samples
        self._min_improvement = min_improvement
        self._active_models: dict[str, str] = {}
        self._proposals: dict[str, RoutingPolicyProposal] = {}
        self._seq = 0

    def set_active_model(self, task_type: str, model_id: str) -> None:
        """Set the currently active model for task_type."""
        self._active_models[task_type] = model_id

    def get_active_model(self, task_type: str) -> str | None:
        """Return currently active model for task_type, if configured."""
        return self._active_models.get(task_type)

    def propose(self, task_type: str) -> RoutingPolicyProposal | None:
        """Propose a routing change if a candidate beats current by min_improvement."""
        ranked = [
            e
            for e in self._scoreboard.top_models(task_type)
            if e.sample_count >= self._min_samples
        ]
        if not ranked:
            return None
        best = ranked[0]
        current_id = self._active_models.get(task_type)
        if current_id == best.model_id:
            return None

        current_score = 0.0
        if current_id is not None:
            cur_entry = self._scoreboard.get_entry(current_id, task_type)
            if cur_entry is not None:
                current_score = cur_entry.avg_score

        delta = best.avg_score - current_score
        if delta < self._min_improvement:
            return None

        self._seq += 1
        pid = f"prop-{self._seq}"
        proposal = RoutingPolicyProposal(
            proposal_id=pid,
            task_type=task_type,
            current_model=current_id,
            recommended_model=best.model_id,
            score_delta=delta,
            sample_count=best.sample_count,
            approved=False,
        )
        self._proposals[pid] = proposal
        return proposal

    def approve(self, proposal_id: str) -> RoutingPolicyProposal:
        """Explicitly approve a proposal and activate its recommended model."""
        prop = self._proposals.get(proposal_id)
        if prop is None:
            raise KeyError(f"Unknown proposal_id {proposal_id!r}")
        approved = replace(prop, approved=True)
        self._proposals[proposal_id] = approved
        self._active_models[approved.task_type] = approved.recommended_model
        return approved


__all__ = ["EvalRoutingUpdater", "RoutingPolicyProposal"]
