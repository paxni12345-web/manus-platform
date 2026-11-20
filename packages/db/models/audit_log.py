"""Append-only ORM model for security and administrative audit logs.

Captures sensitive state-changing actions, targets, metadata, and caller IPs.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, Base, CreatedAtMixin, UlidPkMixin


class AuditLogModel(UlidPkMixin, CreatedAtMixin, Base):
    """Immutable audit trail entry for authentication and admin actions."""

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_created_at", "created_at"),)

    actor: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    target: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    meta: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)


__all__ = ["AuditLogModel"]
