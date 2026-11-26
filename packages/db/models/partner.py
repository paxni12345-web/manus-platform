"""ORM models for reseller partners, managed orgs, and white-label themes.

Callers: PartnerRepository, partners router, partner_worker, Alembic 0026.
Constraints: Strict partner tenant isolation; store verified_at for custom domains.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    TimestampMixin,
    UlidPkMixin,
)


class PartnerModel(UlidPkMixin, TimestampMixin, Base):
    """Authorized reseller/partner account and commercial terms reference."""

    __tablename__ = "partners"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="onboarding", index=True
    )
    tier: Mapped[str] = mapped_column(String(32), nullable=False, default="silver")
    commission_rate: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.15")
    )
    terms_ref: Mapped[str] = mapped_column(String(128), nullable=False, default="")


class PartnerOrgModel(UlidPkMixin, CreatedAtMixin, Base):
    """Mapping between a partner account and a managed customer organization."""

    __tablename__ = "partner_orgs"
    __table_args__ = (
        UniqueConstraint("partner_id", "org_id", name="uq_partner_orgs_partner_org"),
    )

    partner_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("partners.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class WhiteLabelThemeModel(UlidPkMixin, TimestampMixin, Base):
    """Partner white-label branding configuration and verified custom domain."""

    __tablename__ = "white_label_themes"

    partner_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("partners.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    theme: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["PartnerModel", "PartnerOrgModel", "WhiteLabelThemeModel"]
