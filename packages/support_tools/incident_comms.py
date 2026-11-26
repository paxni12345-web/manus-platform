"""Incident communication drafting, approval gate, and status page publishing.

Callers: Incident commander and support communications tools.
Constraints: Requires distinct approver sign-off before publishing externally.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


class IncidentCommsStatus(StrEnum):
    """Workflow state for an incident status notice."""

    draft = "draft"
    approved = "approved"
    published = "published"


@dataclass(frozen=True, slots=True)
class IncidentNotice:
    """Customer-facing incident notice with approval and publish metadata."""

    notice_id: str
    incident_id: str
    title: str
    body: str
    author_id: str
    approved_by: str | None
    status: IncidentCommsStatus
    created_at: datetime
    published_at: datetime | None = None


class IncidentCommsService:
    """Manages incident notice drafts, peer approval, and external publication."""

    def __init__(self) -> None:
        self._notices: dict[str, IncidentNotice] = {}

    def create_draft(
        self,
        *,
        incident_id: str,
        title: str,
        body: str,
        author_id: str,
        now: datetime | None = None,
    ) -> IncidentNotice:
        """Create a draft incident announcement."""
        if not incident_id.strip() or not title.strip() or not body.strip():
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "incident_id, title, and body are required",
            )
        notice = IncidentNotice(
            notice_id=f"inc_{new_ulid()}",
            incident_id=incident_id.strip(),
            title=title.strip(),
            body=body.strip(),
            author_id=author_id,
            approved_by=None,
            status=IncidentCommsStatus.draft,
            created_at=now or utc_now(),
        )
        self._notices[notice.notice_id] = notice
        return notice

    def approve(self, notice_id: str, *, approver_id: str) -> IncidentNotice:
        """Approve a draft notice (approver must differ from author)."""
        notice = self._notices.get(notice_id)
        if notice is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown notice_id")
        if notice.status != IncidentCommsStatus.draft:
            raise AppError(
                ErrorCode.INVALID_TRANSITION, "Only draft notices can be approved"
            )
        if approver_id == notice.author_id:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "Approver must be different from draft author",
            )
        updated = IncidentNotice(
            notice_id=notice.notice_id,
            incident_id=notice.incident_id,
            title=notice.title,
            body=notice.body,
            author_id=notice.author_id,
            approved_by=approver_id,
            status=IncidentCommsStatus.approved,
            created_at=notice.created_at,
        )
        self._notices[notice_id] = updated
        return updated

    def publish(self, notice_id: str, *, now: datetime | None = None) -> IncidentNotice:
        """Publish an approved incident notice to status page / users."""
        notice = self._notices.get(notice_id)
        if notice is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown notice_id")
        if notice.status != IncidentCommsStatus.approved or not notice.approved_by:
            raise AppError(
                ErrorCode.TOOL_NEEDS_APPROVAL,
                "Incident notice must be approved before publishing",
            )
        published = IncidentNotice(
            notice_id=notice.notice_id,
            incident_id=notice.incident_id,
            title=notice.title,
            body=notice.body,
            author_id=notice.author_id,
            approved_by=notice.approved_by,
            status=IncidentCommsStatus.published,
            created_at=notice.created_at,
            published_at=now or utc_now(),
        )
        self._notices[notice_id] = published
        return published


__all__ = ["IncidentCommsService", "IncidentCommsStatus", "IncidentNotice"]
