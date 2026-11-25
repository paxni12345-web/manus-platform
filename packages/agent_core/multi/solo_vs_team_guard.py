"""Guard comparing solo vs team cost/latency before spawning a multi-agent team."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class SoloVsTeamDecision:
    """Decision on whether to run solo or spawn a multi-agent team."""

    mode: str
    reason: str
    estimated_solo_cost_usd: Decimal
    estimated_team_cost_usd: Decimal


class SoloVsTeamGuard:
    """Prevents unnecessary team overhead when solo execution is cheaper/faster."""

    def __init__(
        self,
        *,
        max_cost_multiplier: float = 1.8,
        min_parallel_speedup: float = 1.3,
    ) -> None:
        self.max_cost_multiplier = max_cost_multiplier
        self.min_parallel_speedup = min_parallel_speedup

    def evaluate(
        self,
        *,
        estimated_solo_cost_usd: Decimal,
        estimated_team_cost_usd: Decimal,
        estimated_solo_seconds: float,
        estimated_team_seconds: float,
        requires_distinct_roles: bool = False,
    ) -> SoloVsTeamDecision:
        """Choose 'solo' unless team provides sufficient speedup or role necessity."""
        speedup = (
            estimated_solo_seconds / estimated_team_seconds
            if estimated_team_seconds > 0
            else 1.0
        )
        cost_ratio = (
            float(estimated_team_cost_usd / estimated_solo_cost_usd)
            if estimated_solo_cost_usd > Decimal("0")
            else 1.0
        )

        if not requires_distinct_roles and (
            cost_ratio > self.max_cost_multiplier or speedup < self.min_parallel_speedup
        ):
            return SoloVsTeamDecision(
                mode="solo",
                reason=(
                    f"Solo mode chosen: team cost_ratio={cost_ratio:.2f}x, "
                    f"speedup={speedup:.2f}x."
                ),
                estimated_solo_cost_usd=estimated_solo_cost_usd,
                estimated_team_cost_usd=estimated_team_cost_usd,
            )

        return SoloVsTeamDecision(
            mode="team",
            reason=(
                f"Team mode approved: cost_ratio={cost_ratio:.2f}x, "
                f"speedup={speedup:.2f}x."
            ),
            estimated_solo_cost_usd=estimated_solo_cost_usd,
            estimated_team_cost_usd=estimated_team_cost_usd,
        )


__all__ = ["SoloVsTeamDecision", "SoloVsTeamGuard"]
