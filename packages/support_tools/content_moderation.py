"""Content moderation queue, review decisions, and appeal timeline workflow.

Callers: Trust & safety moderation queue and user appeal handlers.
Constraints: Every state transition appends an immutable timeline event.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


class ModerationStatus(StrEnum):
    """Lifecycle states of a reported content item."""

    queued = "queued"
    removed = "removed"
    kept = "kept"
    appealed = "appealed"
    appeal_granted = "appeal_granted"
    appeal_denied = "appeal_denied"


@dataclass(frozen=True, slots=True)
class ModerationTimelineEvent:
    """Single timestamped step in a moderation/appeal case."""

    status: ModerationStatus
    actor_id: str
    note: str
    occurred_at: datetime


@dataclass
class ModerationCase:
    """Reported content moderation case with full decision & appeal timeline."""

    case_id: str
    content_id: str
    reporter_id: str
    reason: str
    status: ModerationStatus = ModerationStatus.queued
    timeline: list[ModerationTimelineEvent] = field(default_factory=list)


class ContentModerationPipeline:
    """Manages reported content queue, moderator decisions, and user appeals."""

    def __init__(self) -> None:
        self._cases: dict[str, ModerationCase] = {}

    def enqueue(
        self,
        *,
        content_id: str,
        reporter_id: str,
        reason: str,
        now: datetime | None = None,
    ) -> ModerationCase:
        """Add a reported content item to the moderation queue."""
        if not content_id.strip() or not reason.strip():
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "content_id and reason are required"
            )
        ts = now or utc_now()
        case = ModerationCase(
            case_id=f"mod_{new_ulid()}",
            content_id=content_id.strip(),
            reporter_id=reporter_id,
            reason=reason.strip(),
            status=ModerationStatus.queued,
            timeline=[
                ModerationTimelineEvent(
                    status=ModerationStatus.queued,
                    actor_id=reporter_id,
                    note=reason.strip(),
                    occurred_at=ts,
                )
            ],
        )
        self._cases[case.case_id] = case
        return case

    def decide(
        self,
        case_id: str,
        *,
        remove: bool,
        moderator_id: str,
        note: str,
        now: datetime | None = None,
    ) -> ModerationCase:
        """Record initial moderator decision (removed or kept)."""
        case = self._cases.get(case_id)
        if case is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown case_id")
        if case.status != ModerationStatus.queued:
            raise AppError(ErrorCode.INVALID_TRANSITION, "Case is not in queued state")
        new_status = ModerationStatus.removed if remove else ModerationStatus.kept
        case.status = new_status
        case.timeline.append(
            ModerationTimelineEvent(
                status=new_status,
                actor_id=moderator_id,
                note=note.strip(),
                occurred_at=now or utc_now(),
            )
        )
        return case

    def submit_appeal(
        self,
        case_id: str,
        *,
        appellant_id: str,
        argument: str,
        now: datetime | None = None,
    ) -> ModerationCase:
        """Allow appeal of a removed content decision."""
        case = self._cases.get(case_id)
        if case is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown case_id")
        if case.status != ModerationStatus.removed:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                "Only removed content can be appealed",
            )
        if not argument.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "Appeal argument is required")
        case.status = ModerationStatus.appealed
        case.timeline.append(
            ModerationTimelineEvent(
                status=ModerationStatus.appealed,
                actor_id=appellant_id,
                note=argument.strip(),
                occurred_at=now or utc_now(),
            )
        )
        return case

    def resolve_appeal(
        self,
        case_id: str,
        *,
        grant: bool,
        reviewer_id: str,
        note: str,
        now: datetime | None = None,
    ) -> ModerationCase:
        """Resolve an appealed moderation case."""
        case = self._cases.get(case_id)
        if case is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown case_id")
        if case.status != ModerationStatus.appealed:
            raise AppError(ErrorCode.INVALID_TRANSITION, "Case is not under appeal")
        new_status = (
            ModerationStatus.appeal_granted if grant else ModerationStatus.appeal_denied
        )
        case.status = new_status
        case.timeline.append(
            ModerationTimelineEvent(
                status=new_status,
                actor_id=reviewer_id,
                note=note.strip(),
                occurred_at=now or utc_now(),
            )
        )
        return case


__all__ = [
    "ContentModerationPipeline",
    "ModerationCase",
    "ModerationStatus",
    "ModerationTimelineEvent",
]
