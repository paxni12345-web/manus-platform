"""ORM model for organization membership and RBAC roles.

Callers: org_repo, RBAC policy evaluator, and API members router.
Constraints: Composite primary key (org_id, user_id).
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.org import Role
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin


class MemberModel(CreatedAtMixin, Base):
    """Organization membership row binding a user to an org and RBAC role."""

    __tablename__ = "members"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=Role.member.value,
        server_default=Role.member.value,
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="active", server_default="active"
    )


__all__ = ["MemberModel"]
