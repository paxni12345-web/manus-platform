"""ORM model for marketplace listing reviews and ratings.

Callers: MarketplaceRepository, marketplace router, marketplace_worker, Alembic 0026.
Constraints: One review per (listing_id, user_id) enforced by unique constraint.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ListingReviewModel(UlidPkMixin, CreatedAtMixin, Base):
    """Verified installer rating and review text for a marketplace listing."""

    __tablename__ = "listing_reviews"
    __table_args__ = (
        UniqueConstraint(
            "listing_id", "user_id", name="uq_listing_reviews_listing_user"
        ),
    )

    listing_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    body: Mapped[str] = mapped_column(String(2000), nullable=False, default="")


__all__ = ["ListingReviewModel"]
