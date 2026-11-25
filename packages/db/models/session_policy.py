"""ORM models for organization session policies and IP allowlists.

Callers: EnterpriseRepository, session_policies router, ip_allowlist middleware.
Constraints: Scoped per organization via org_id FK.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class OrgSessionPolicyModel(UlidPkMixin, TimestampMixin, Base):
    """Organization session lifetime, idle timeout, and device limits."""

    __tablename__ = "org_session_policies"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    policy: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )


class OrgIpAllowlistModel(UlidPkMixin, TimestampMixin, Base):
    """Organization CIDR IP allowlist configuration."""

    __tablename__ = "org_ip_allowlists"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    cidrs: Mapped[list[str]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=list,
    )
    trust_proxy_headers: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    recovery_bypass_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )


__all__ = ["OrgIpAllowlistModel", "OrgSessionPolicyModel"]
