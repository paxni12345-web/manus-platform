"""Wide-research map-reduce coordinator with bounded concurrency & progress.

Callers: agent_core/orchestration/__init__.py, agent_core/subagent_manager.py.
Constraints: Enforces max_concurrency, reports partial failures, aggregates findings.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field

from packages.agent_core.orchestration.aggregator import (
    AggregatedReport,
    ResearchFinding,
    aggregate_findings,
)
from packages.agent_core.orchestration.progress import ThrottledProgressEmitter

type MapWorker[T] = Callable[[T], Awaitable[Sequence[ResearchFinding]]]


@dataclass(slots=True)
class WideResearchResult[T]:
    """Result of mapping N items across bounded subagents and reducing findings."""

    total: int
    succeeded: int
    failed_items: list[tuple[int, T, str]] = field(default_factory=list)
    report: AggregatedReport = field(default_factory=AggregatedReport)


async def run_wide_research[T](
    items: Sequence[T],
    worker: MapWorker[T],
    *,
    max_concurrency: int = 5,
    progress: ThrottledProgressEmitter | None = None,
) -> WideResearchResult[T]:
    """Map items concurrently (<= max_concurrency) and reduce into AggregatedReport."""
    if max_concurrency <= 0:
        raise ValueError("max_concurrency must be positive")
    total = len(items)
    if total == 0:
        return WideResearchResult(total=0, succeeded=0)

    sem = asyncio.Semaphore(max_concurrency)
    findings: list[ResearchFinding] = []
    failed_items: list[tuple[int, T, str]] = []
    done = 0
    succeeded = 0
    lock = asyncio.Lock()

    async def _run_one(idx: int, item: T) -> None:
        nonlocal done, succeeded
        async with sem:
            try:
                res = await worker(item)
                async with lock:
                    findings.extend(res)
                    succeeded += 1
                    done += 1
                    cur_done, cur_fail = done, len(failed_items)
            except Exception as exc:
                async with lock:
                    failed_items.append((idx, item, str(exc)))
                    done += 1
                    cur_done, cur_fail = done, len(failed_items)
            if progress is not None:
                await progress.maybe_emit(done=cur_done, total=total, failed=cur_fail)

    await asyncio.gather(*(_run_one(i, it) for i, it in enumerate(items)))
    report = aggregate_findings(findings)
    return WideResearchResult(
        total=total,
        succeeded=succeeded,
        failed_items=failed_items,
        report=report,
    )
