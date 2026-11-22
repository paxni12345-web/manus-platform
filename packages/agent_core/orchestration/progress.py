"""Throttled WideResearchProgress event emitter.

Callers: agent_core/orchestration/map_reduce.py.
Constraints: Enforces minimum interval between emissions except on completion.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from packages.contracts.common import TaskId
from packages.contracts.events.base import EventType
from packages.contracts.events.ext import WideResearchProgress
from packages.contracts.tool import EventEmitterPort


class ThrottledProgressEmitter:
    """Emit WideResearchProgress events without flooding SSE streams."""

    def __init__(
        self,
        *,
        task_id: TaskId,
        emitter: EventEmitterPort | None,
        min_interval_s: float = 0.5,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._task_id = task_id
        self._emitter = emitter
        self._min_interval_s = max(0.0, min_interval_s)
        self._clock = clock or time.monotonic
        self._last_emit_ts: float | None = None
        self.emitted_count: int = 0

    async def maybe_emit(
        self, *, done: int, total: int, failed: int = 0, force: bool = False
    ) -> bool:
        """Emit WideResearchProgress if interval elapsed or work finished."""
        now = self._clock()
        is_final = total > 0 and done >= total
        if not force and not is_final and self._last_emit_ts is not None:
            if (now - self._last_emit_ts) < self._min_interval_s:
                return False

        self._last_emit_ts = now
        self.emitted_count += 1
        if self._emitter is not None:
            payload = WideResearchProgress(
                done=done, total=total, failed=failed
            ).model_dump(mode="json")
            await self._emitter.emit(
                self._task_id, EventType.wide_research_progress, payload
            )
        return True
