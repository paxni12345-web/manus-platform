"""Unit tests for packages/agent_core/orchestration/map_reduce.py."""

from __future__ import annotations

import asyncio

import pytest

from packages.agent_core.orchestration.aggregator import ResearchFinding
from packages.agent_core.orchestration.map_reduce import run_wide_research


@pytest.mark.asyncio
async def test_wide_research_n50_bounds_concurrency_and_reports_failures() -> None:
    active = 0
    peak = 0

    async def worker(idx: int) -> list[ResearchFinding]:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.001)
        active -= 1
        if idx in {7, 23}:
            raise RuntimeError(f"failed-{idx}")
        return [
            ResearchFinding(
                topic=f"Item-{idx}",
                summary=f"Fact {idx}",
                source_url=f"https://src/{idx}",
            )
        ]

    res = await run_wide_research(list(range(50)), worker, max_concurrency=5)
    assert peak <= 5
    assert res.total == 50
    assert res.succeeded == 48
    assert len(res.failed_items) == 2
    assert len(res.report.rows) == 48
