"""Unit tests for packages.agent_core.multi.fanout_reduce."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.multi.fanout_reduce import FanoutReducer


async def test_fanout_stops_on_budget_and_reports_completed_subset() -> None:
    """Exceeding budget_cap_usd stops remaining batches and reduces completed items."""
    reducer = FanoutReducer()

    async def worker(item: int) -> tuple[int, Decimal]:
        return item * 2, Decimal("0.25")

    report = await reducer.run(
        items=list(range(10)),
        worker_fn=worker,
        reducer_fn=lambda xs: sum(xs),
        max_concurrency=2,
        budget_cap_usd=Decimal("1.00"),
    )
    assert report.budget_exhausted is True
    assert report.completed_count == 4
    assert report.skipped_count == 6
    assert report.total_cost_usd == Decimal("1.00")
    assert report.reduced_output == sum(x * 2 for x in range(4))
