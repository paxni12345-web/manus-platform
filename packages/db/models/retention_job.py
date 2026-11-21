"""ORM model for PDPA/GDPR data export and deletion retention jobs.

Callers: retention_repo, retention worker, and API privacy router.
Constraints: Tracks job lifecycle queued|running|completed|failed and artifact_key.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import ULID_TYPE, Base, UlidPkMixin


class RetentionJobModel(UlidPkMixin, Base):
    """Asynchronous user/org data export or deletion request."""

    __tablename__ = "retention_jobs"
    __table_args__ = (
        Index("ix_retention_jobs_owner_status", "owner_type", "owner_id", "status"),
    )

    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="queued", server_default="queued"
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    artifact_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)


__all__ = ["RetentionJobModel"]
