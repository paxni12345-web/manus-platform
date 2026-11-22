"""Inbound email filter trigger adapter.

Callers: TriggerIngestWorker and unit tests.
Constraints: Normalizes sender/subject/labels and evaluates trigger filter DSL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.event_matching import matches_filter


@dataclass(frozen=True, slots=True)
class EmailEvent:
    """Normalized inbound email event from Gmail or email connector."""

    message_id: str
    sender: str
    subject: str
    snippet: str = ""
    labels: list[str] = field(default_factory=list)

    def to_payload(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "sender": self.sender,
            "subject": self.subject,
            "snippet": self.snippet,
            "labels": list(self.labels),
        }


def match_email_trigger(trigger: Trigger, email: EmailEvent) -> bool:
    """Return True if enabled email Trigger matches the normalized EmailEvent."""
    if not trigger.enabled or trigger.type != TriggerType.email:
        return False
    return matches_filter(trigger.filter, email.to_payload())


__all__ = ["EmailEvent", "match_email_trigger"]
