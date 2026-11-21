"""ORM model for multi-tenant organizations.

Callers: org_repo, API orgs/workspaces routers, and Alembic migrations.
Constraints: slug is globally unique.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import Base, CreatedAtMixin, UlidPkMixin


class OrganizationModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent organization tenant entity."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    plan_id: Mapped[str] = mapped_column(
        String(64), nullable=False, default="free", server_default="free"
    )
    sso_enforced: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )


__all__ = ["OrganizationModel"]
