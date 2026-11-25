"""Multi-agent telemetry metrics: team size, wait latency, failure rate, and ROI."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class TeamTelemetrySnapshot:
    """Aggregated telemetry for evaluating multi-agent team effectiveness."""

    team_size: int
    avg_wait_ms: float
    failure_rate: float
    team_cost_usd: Decimal
    estimated_solo_cost_usd: Decimal
    cost_ratio: float


class TeamTelemetry:
    """Collects per-run team metrics and computes solo-vs-team cost ratio."""

    @staticmethod
    def summarize(
        *,
        total_agents: int,
        failed_agents: int,
        wait_times_ms: list[float],
        team_cost_usd: Decimal,
        estimated_solo_cost_usd: Decimal,
    ) -> TeamTelemetrySnapshot:
        """Compute summary telemetry snapshot for a completed team run."""
        avg_wait = sum(wait_times_ms) / len(wait_times_ms) if wait_times_ms else 0.0
        failure_rate = failed_agents / total_agents if total_agents > 0 else 0.0
        cost_ratio = (
            float(team_cost_usd / estimated_solo_cost_usd)
            if estimated_solo_cost_usd > Decimal("0")
            else 1.0
        )
        return TeamTelemetrySnapshot(
            team_size=total_agents,
            avg_wait_ms=avg_wait,
            failure_rate=failure_rate,
            team_cost_usd=team_cost_usd,
            estimated_solo_cost_usd=estimated_solo_cost_usd,
            cost_ratio=cost_ratio,
        )


__all__ = ["TeamTelemetry", "TeamTelemetrySnapshot"]
