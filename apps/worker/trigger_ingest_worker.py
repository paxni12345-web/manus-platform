"""Inbound webhook/email/connector trigger -> task creation worker.

Callers: apps/worker/main.py and unit tests.
Constraints: Deduplicates events, enforces rate limits, wraps untrusted payloads.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable

from packages.contracts.common import TaskId
from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.payload_templating import render_trigger_prompt
from packages.scheduler.trigger_registry import TriggerRegistry
from packages.scheduler.triggers.rate_limit import TriggerRateLimiter


@runtime_checkable
class TriggerTaskCreatorPort(Protocol):
    """Port for creating an autonomous task from a matched trigger."""

    async def create_triggered_task(
        self, *, trigger: Trigger, prompt: str, event_id: str
    ) -> TaskId: ...


class TriggerIngestWorker:
    """Processes incoming trigger events into deduplicated, rate-limited tasks."""

    def __init__(
        self,
        *,
        registry: TriggerRegistry,
        task_creator: TriggerTaskCreatorPort,
        rate_limiter: TriggerRateLimiter | None = None,
    ) -> None:
        self._registry = registry
        self._task_creator = task_creator
        self._rate_limiter = rate_limiter or TriggerRateLimiter()
        self._processed_events: set[tuple[str, str]] = set()

    async def process_event(
        self,
        *,
        trigger_type: TriggerType,
        event_id: str,
        payload: Mapping[str, Any],
        owner_id: str | None = None,
    ) -> list[TaskId]:
        """Match triggers, deduplicate by (trigger_id, event_id), and create tasks."""
        matched = self._registry.match(
            trigger_type=trigger_type, payload=payload, owner_id=owner_id
        )
        created: list[TaskId] = []
        for trig in matched:
            dedupe_key = (trig.id, event_id)
            if dedupe_key in self._processed_events:
                continue
            self._rate_limiter.check_and_record(
                owner_id=trig.owner_id, trigger_id=trig.id
            )
            prompt = render_trigger_prompt(trig.prompt_template, payload)
            task_id = await self._task_creator.create_triggered_task(
                trigger=trig, prompt=prompt, event_id=event_id
            )
            self._processed_events.add(dedupe_key)
            created.append(task_id)
        return created


__all__ = ["TriggerIngestWorker", "TriggerTaskCreatorPort"]
