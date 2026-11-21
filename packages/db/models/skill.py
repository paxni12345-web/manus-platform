"""ORM model for installed progressive-disclosure skills.

Callers: skill_repo, skills registry/loader, and API skills router.
Constraints: UniqueConstraint(owner_type, owner_id, name, version).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class SkillModel(UlidPkMixin, CreatedAtMixin, Base):
    """Installed skill manifest and integrity digest scoped to an owner."""

    __tablename__ = "skills"
    __table_args__ = (
        UniqueConstraint(
            "owner_type",
            "owner_id",
            "name",
            "version",
            name="uq_skills_owner_name_version",
        ),
        Index("ix_skills_owner_enabled", "owner_type", "owner_id", "enabled"),
    )

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0", server_default="1.0.0"
    )
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="user", server_default="user"
    )
    manifest: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


__all__ = ["SkillModel"]
