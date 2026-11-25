"""Wide fan-out/reduce pattern with concurrency and budget caps."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TypeVar

ItemT = TypeVar("ItemT")
ResultT = TypeVar("ResultT")


@dataclass(frozen=True, slots=True)
class FanoutReport:
    """Aggregated fan-out/reduce output with budget and completion metadata."""

    completed_count: int
    skipped_count: int
    total_cost_usd: Decimal
    budget_exhausted: bool
    reduced_output: object


class FanoutReducer:
    """Fans out work across many items under concurrency and budget caps."""

    async def run(
        self,
        *,
        items: Sequence[ItemT],
        worker_fn: Callable[[ItemT], Awaitable[tuple[ResultT, Decimal]]],
        reducer_fn: Callable[[list[ResultT]], object],
        max_concurrency: int = 8,
        budget_cap_usd: Decimal = Decimal("2.000000"),
    ) -> FanoutReport:
        """Process items in bounded batches, stopping when budget_cap_usd is hit."""
        batch_size = max(1, max_concurrency)
        collected: list[ResultT] = []
        spent = Decimal("0")
        budget_exhausted = False
        processed = 0

        for idx in range(0, len(items), batch_size):
            if spent >= budget_cap_usd:
                budget_exhausted = True
                break
            batch = items[idx : idx + batch_size]
            outcomes = await asyncio.gather(*(worker_fn(item) for item in batch))
            for result, cost in outcomes:
                processed += 1
                collected.append(result)
                spent += cost

        if spent >= budget_cap_usd and processed < len(items):
            budget_exhausted = True

        reduced = reducer_fn(collected)
        return FanoutReport(
            completed_count=len(collected),
            skipped_count=len(items) - len(collected),
            total_cost_usd=spent,
            budget_exhausted=budget_exhausted,
            reduced_output=reduced,
        )


__all__ = ["FanoutReducer", "FanoutReport"]
