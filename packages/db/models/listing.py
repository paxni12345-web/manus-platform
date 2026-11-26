"""ORM models for marketplace listings and immutable listing versions.

Callers: MarketplaceRepository, API routers, workers, and Alembic 0026.
Constraints: Keep <= 280 LOC; never import packages.db.models.__init__.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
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


class ListingModel(UlidPkMixin, TimestampMixin, Base):
    """Published or draft marketplace asset catalog entry."""

    __tablename__ = "listings"

    type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", index=True
    )
    visibility: Mapped[str] = mapped_column(
        String(32), nullable=False, default="public"
    )
    pricing_model: Mapped[str] = mapped_column(
        String(32), nullable=False, default="free"
    )
    price_amount: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00")
    )
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="usd")
    latest_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="0.1.0"
    )
    install_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ListingVersionModel(UlidPkMixin, CreatedAtMixin, Base):
    """Immutable versioned bundle metadata and manifest for a marketplace listing."""

    __tablename__ = "listing_versions"
    __table_args__ = (
        UniqueConstraint(
            "listing_id", "version", name="uq_listing_versions_listing_ver"
        ),
    )

    listing_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    bundle_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(128), nullable=False)
    manifest: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_scan"
    )


__all__ = ["ListingModel", "ListingVersionModel"]
