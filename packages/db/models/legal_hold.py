"""ORM models for legal holds and custodian acknowledgements.

Callers: EnterpriseRepository, legal_holds router, hold_sweeper worker.
Constraints: Preserves hold scope and release timestamp for eDiscovery.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class LegalHoldModel(UlidPkMixin, CreatedAtMixin, Base):
    """Organization legal hold preventing deletion across covered scopes."""

    __tablename__ = "legal_holds"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scope: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", index=True
    )
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class HoldCustodianModel(UlidPkMixin, CreatedAtMixin, Base):
    """Custodian assignment and acknowledgement status for a legal hold."""

    __tablename__ = "hold_custodians"

    hold_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("legal_holds.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    custodian_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    note: Mapped[str] = mapped_column(String(512), nullable=False, default="")


__all__ = ["HoldCustodianModel", "LegalHoldModel"]
