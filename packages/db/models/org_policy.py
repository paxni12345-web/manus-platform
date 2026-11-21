"""ORM model for organization security/tool/egress policies with OCC version.

Callers: org_repo, PolicyEvaluator, and API policies router.
Constraints: Optimistic concurrency control via version >= 1.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, TimestampMixin


class OrgPolicyModel(TimestampMixin, Base):
    """Per-organization JSONB policy document with optimistic locking version."""

    __tablename__ = "org_policies"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_org_policies_version_positive"),
    )

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    policy: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    updated_by: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


__all__ = ["OrgPolicyModel"]
