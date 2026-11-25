"""In-process telemetry counters for the Ext2 self-learning pipeline.

Callers: learning_worker, API learning router.
Constraints: Pure counters/averages, no PII; <= 300 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class LearningMetrics:
    """Tracks proposal approval rates, eval score deltas, and token/cost impact."""

    proposals_created: int = 0
    proposals_approved: int = 0
    proposals_rejected: int = 0
    proposals_forgotten: int = 0
    eval_deltas: list[float] = field(default_factory=list)
    total_cost_usd: float = 0.0

    def record_proposal_created(self) -> None:
        self.proposals_created += 1

    def record_decision(self, *, approved: bool) -> None:
        if approved:
            self.proposals_approved += 1
        else:
            self.proposals_rejected += 1

    def record_forgotten(self, count: int = 1) -> None:
        self.proposals_forgotten += max(0, count)

    def record_eval_delta(self, delta: float) -> None:
        self.eval_deltas.append(delta)

    def record_cost(self, cost_usd: float) -> None:
        self.total_cost_usd += max(0.0, cost_usd)

    def snapshot(self) -> dict[str, float | int]:
        """Return a JSON-serializable summary of learning pipeline metrics."""
        decided = self.proposals_approved + self.proposals_rejected
        approval_rate = (self.proposals_approved / decided) if decided > 0 else 0.0
        avg_eval_delta = (
            sum(self.eval_deltas) / len(self.eval_deltas) if self.eval_deltas else 0.0
        )
        return {
            "proposals_created": self.proposals_created,
            "proposals_approved": self.proposals_approved,
            "proposals_rejected": self.proposals_rejected,
            "proposals_forgotten": self.proposals_forgotten,
            "approval_rate": round(approval_rate, 4),
            "avg_eval_delta": round(avg_eval_delta, 4),
            "total_cost_usd": round(self.total_cost_usd, 6),
        }


__all__ = ["LearningMetrics"]
