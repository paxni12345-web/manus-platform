"""Budget-constrained UCB1 multi-armed bandit for prompt variant selection."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(slots=True)
class BanditArmStats:
    variant_id: str
    pulls: int = 0
    total_reward: float = 0.0
    total_cost_usd: float = 0.0

    @property
    def mean_reward(self) -> float:
        return self.total_reward / self.pulls if self.pulls > 0 else 0.0


class PromptBandit:
    """UCB1 bandit selecting prompt variants under a fixed USD evaluation budget."""

    def __init__(
        self,
        variant_ids: tuple[str, ...],
        budget_usd: float,
        exploration_c: float = 1.41,
    ) -> None:
        if not variant_ids:
            raise ValueError("variant_ids must not be empty")
        if budget_usd <= 0.0:
            raise ValueError("budget_usd must be positive")
        self.budget_usd = budget_usd
        self.exploration_c = exploration_c
        self.spent_usd = 0.0
        self.arms: dict[str, BanditArmStats] = {
            vid: BanditArmStats(variant_id=vid) for vid in variant_ids
        }

    def select_arm(self, estimated_cost_usd: float = 0.01) -> str | None:
        if self.spent_usd + estimated_cost_usd > self.budget_usd:
            return None

        for vid, stats in self.arms.items():
            if stats.pulls == 0:
                return vid

        total_pulls = sum(s.pulls for s in self.arms.values())
        best_vid = max(
            self.arms,
            key=lambda vid: (
                self.arms[vid].mean_reward
                + self.exploration_c
                * math.sqrt(math.log(total_pulls) / self.arms[vid].pulls)
            ),
        )
        return best_vid

    def record_outcome(self, variant_id: str, reward: float, cost_usd: float) -> None:
        stats = self.arms[variant_id]
        stats.pulls += 1
        stats.total_reward += reward
        stats.total_cost_usd += cost_usd
        self.spent_usd += cost_usd
