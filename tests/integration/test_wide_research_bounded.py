"""Integration test: wide research map-reduce enforces bounded concurrency."""

from __future__ import annotations

import asyncio

import pytest

from packages.agent_core.orchestration.aggregator import ResearchFinding
from packages.agent_core.orchestration.map_reduce import run_wide_research


@pytest.mark.integration
async def test_wide_research_enforces_max_concurrency_and_aggregates() -> None:
    active = 0
    peak = 0

    async def _worker(item: str) -> list[ResearchFinding]:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return [
            ResearchFinding(
                topic=item,
                summary=f"Result for {item}",
                source_url=f"https://example.com/{item}",
            )
        ]

    result = await run_wide_research(
        ["a", "b", "c", "d", "e", "f"], _worker, max_concurrency=2
    )
    assert peak <= 2
    assert result.total == 6
    assert result.succeeded == 6
    assert result.failed_items == []
