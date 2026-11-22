"""Trigger registration and event-to-trigger matching registry.

Callers: TriggerIngestWorker, API triggers router, and unit tests.
Constraints: Dispatches only enabled triggers whose type and filter match.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.event_matching import matches_filter


class TriggerRegistry:
    """In-memory registry mapping TriggerTypes to configured Trigger rules."""

    def __init__(self) -> None:
        self._triggers: dict[str, Trigger] = {}

    def register(self, trigger: Trigger) -> None:
        """Register or update a trigger."""
        self._triggers[trigger.id] = trigger

    def unregister(self, trigger_id: str) -> None:
        """Remove a trigger by ID if present."""
        self._triggers.pop(trigger_id, None)

    def match(
        self,
        *,
        trigger_type: TriggerType,
        payload: Mapping[str, Any],
        owner_id: str | None = None,
    ) -> list[Trigger]:
        """Return all enabled triggers matching trigger_type and payload filter."""
        matched: list[Trigger] = []
        for trig in self._triggers.values():
            if not trig.enabled or trig.type != trigger_type:
                continue
            if owner_id is not None and trig.owner_id != owner_id:
                continue
            if matches_filter(trig.filter, payload):
                matched.append(trig)
        return matched


__all__ = ["TriggerRegistry"]
