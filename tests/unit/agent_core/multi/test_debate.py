"""Unit tests for packages.agent_core.multi.debate."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.multi.debate import DebateCoordinator, DebateTurn


async def test_debate_skipped_for_trivial_task() -> None:
    """Easy/trivial decisions bypass debate with zero cost."""
    coord = DebateCoordinator(policy_allows=True, max_rounds=2)

    async def unused(*_args: object) -> DebateTurn:
        raise AssertionError("Should not run for trivial tasks")

    async def unused_judge(*_args: object) -> tuple[str, str, Decimal]:
        raise AssertionError("Judge should not run for trivial tasks")

    res = await coord.run(
        question="Pick button color",
        is_hard_decision=False,
        budget_usd=Decimal("0.50"),
        proponent=unused,
        opponent=unused,
        judge=unused_judge,
    )
    assert res.used_debate is False
    assert res.total_cost_usd == Decimal("0")


async def test_debate_stops_within_budget() -> None:
    """Debate stops adding rounds when budget_usd would be exceeded."""
    coord = DebateCoordinator(policy_allows=True, max_rounds=5)

    async def proponent(_q: str, r: int) -> DebateTurn:
        return DebateTurn(
            speaker="proponent", argument=f"pro-{r}", cost_usd=Decimal("0.15")
        )

    async def opponent(_q: str, r: int) -> DebateTurn:
        return DebateTurn(
            speaker="opponent", argument=f"opp-{r}", cost_usd=Decimal("0.15")
        )

    async def judge(_q: str, turns: list[DebateTurn]) -> tuple[str, str, Decimal]:
        return ("adopt_a", f"Evaluated {len(turns)} turns", Decimal("0.05"))

    res = await coord.run(
        question="Select storage architecture",
        is_hard_decision=True,
        budget_usd=Decimal("0.40"),
        proponent=proponent,
        opponent=opponent,
        judge=judge,
    )
    assert res.used_debate is True
    assert len(res.turns) == 2
    assert res.total_cost_usd <= Decimal("0.45")
