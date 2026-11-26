"""Privacy-preserving user activity timeline viewer for customer support.

Callers: Support dashboard and impersonation diagnostic views.
Constraints: Redacts sensitive user content by default unless explicitly permitted.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

_REDACTED = "[REDACTED]"


class TimelineEventKind(StrEnum):
    """High-level user timeline event categories."""

    login = "login"
    task = "task"
    error = "error"
    billing = "billing"


@dataclass(frozen=True, slots=True)
class RawTimelineEvent:
    """Internal event record containing potentially sensitive user content."""

    event_id: str
    user_id: str
    kind: TimelineEventKind
    occurred_at: datetime
    summary: str
    sensitive_content: str = ""


@dataclass(frozen=True, slots=True)
class TimelineViewEntry:
    """Support-safe timeline entry with content redacted unless scoped permission."""

    event_id: str
    user_id: str
    kind: TimelineEventKind
    occurred_at: datetime
    summary: str
    content: str
    redacted: bool


def build_user_timeline(
    events: Sequence[RawTimelineEvent],
    *,
    allow_sensitive_content: bool = False,
) -> list[TimelineViewEntry]:
    """Return chronologically sorted timeline entries with default content redaction."""
    ordered = sorted(events, key=lambda e: e.occurred_at)
    result: list[TimelineViewEntry] = []
    for ev in ordered:
        has_secret = bool(ev.sensitive_content)
        show_content = allow_sensitive_content or not has_secret
        result.append(
            TimelineViewEntry(
                event_id=ev.event_id,
                user_id=ev.user_id,
                kind=ev.kind,
                occurred_at=ev.occurred_at,
                summary=ev.summary,
                content=ev.sensitive_content if show_content else _REDACTED,
                redacted=not show_content,
            )
        )
    return result


__all__ = [
    "RawTimelineEvent",
    "TimelineEventKind",
    "TimelineViewEntry",
    "build_user_timeline",
]
