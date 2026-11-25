"""Unit tests for packages.agent_core.multi.critique_loop."""

from __future__ import annotations

from packages.agent_core.multi.critique_loop import CritiqueFeedback, CritiqueLoop


async def test_critique_loop_stops_within_max_rounds() -> None:
    """Loop terminates at max_rounds even when reviewer never approves."""
    loop = CritiqueLoop(max_rounds=3)

    async def worker(round_idx: int, feedback: str | None) -> str:
        return f"draft-{round_idx}:{feedback or 'init'}"

    async def reviewer(round_idx: int, _output: str) -> CritiqueFeedback:
        return CritiqueFeedback(approved=False, feedback=f"fix-{round_idx}")

    result = await loop.run(worker=worker, reviewer=reviewer)
    assert result.approved is False
    assert result.rounds_used == 3
    assert len(result.history) == 3


async def test_critique_loop_exits_early_on_approval() -> None:
    """Loop stops immediately once reviewer approves."""
    loop = CritiqueLoop(max_rounds=4)

    async def worker(round_idx: int, _feedback: str | None) -> str:
        return f"v{round_idx}"

    async def reviewer(round_idx: int, _output: str) -> CritiqueFeedback:
        return CritiqueFeedback(
            approved=round_idx == 2, feedback="ok" if round_idx == 2 else "more"
        )

    result = await loop.run(worker=worker, reviewer=reviewer)
    assert result.approved is True
    assert result.rounds_used == 2
    assert result.final_output == "v2"
