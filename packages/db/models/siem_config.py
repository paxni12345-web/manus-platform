"""ORM model for organization SIEM export destination configurations.

Callers: EnterpriseRepository, siem router, and siem_worker.
Constraints: Stores secret_ref only; raw SIEM secret is never stored or returned.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class SiemConfigModel(UlidPkMixin, TimestampMixin, Base):
    """SIEM export destination metadata bound to an organization."""

    __tablename__ = "siem_configs"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(512), nullable=False)
    secret_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


__all__ = ["SiemConfigModel"]
