"""Unit tests for packages.agent_core.multi.solo_vs_team_guard."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.multi.solo_vs_team_guard import SoloVsTeamGuard


def test_selects_solo_when_team_is_not_worth_overhead() -> None:
    """Guard selects solo mode when team cost is high and speedup is minimal."""
    guard = SoloVsTeamGuard(max_cost_multiplier=1.5, min_parallel_speedup=1.3)
    decision = guard.evaluate(
        estimated_solo_cost_usd=Decimal("0.20"),
        estimated_team_cost_usd=Decimal("0.60"),
        estimated_solo_seconds=30.0,
        estimated_team_seconds=25.0,
        requires_distinct_roles=False,
    )
    assert decision.mode == "solo"
    assert "Solo mode chosen" in decision.reason


def test_approves_team_when_parallel_speedup_and_cost_are_justified() -> None:
    """Guard approves team mode when parallel speedup justifies modest cost."""
    guard = SoloVsTeamGuard(max_cost_multiplier=1.8, min_parallel_speedup=1.3)
    decision = guard.evaluate(
        estimated_solo_cost_usd=Decimal("0.40"),
        estimated_team_cost_usd=Decimal("0.50"),
        estimated_solo_seconds=120.0,
        estimated_team_seconds=45.0,
        requires_distinct_roles=False,
    )
    assert decision.mode == "team"
