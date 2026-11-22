"""Connector event adapter normalizing provider webhooks into trigger events.

Callers: TriggerIngestWorker and unit tests.
Constraints: Normalizes provider, event_type, and entity fields safely.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class NormalizedConnectorEvent:
    """Canonical connector event representation for trigger matching."""

    connector_id: str
    event_type: str
    event_id: str
    data: dict[str, Any]

    def to_payload(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "event_type": self.event_type,
            "event_id": self.event_id,
            **self.data,
        }


def normalize_connector_event(
    *,
    connector_id: str,
    raw_event: Mapping[str, Any],
) -> NormalizedConnectorEvent:
    """Convert a provider-specific event dict into NormalizedConnectorEvent."""
    event_type = str(raw_event.get("type") or raw_event.get("event_type") or "unknown")
    event_id = str(raw_event.get("id") or raw_event.get("event_id") or "")
    data = dict(raw_event)
    return NormalizedConnectorEvent(
        connector_id=connector_id,
        event_type=event_type,
        event_id=event_id,
        data=data,
    )


__all__ = ["NormalizedConnectorEvent", "normalize_connector_event"]
