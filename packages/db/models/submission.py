"""ORM model for marketplace bundle submissions and review decisions.

Callers: MarketplaceRepository, admin review router, marketplace_worker, Alembic 0026.
Constraints: Submitter must not be the reviewer (enforced in repo/service).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class SubmissionModel(UlidPkMixin, TimestampMixin, Base):
    """Creator submission record tracking automated scan and human review."""

    __tablename__ = "submissions"

    listing_version_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("listing_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    submitter_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    scan_result: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    reviewer: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decision: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_scan"
    )
    reason: Mapped[str | None] = mapped_column(String(512), nullable=True)


__all__ = ["SubmissionModel"]
