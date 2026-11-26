"""Async repository for marketplace listings, versions, reviews, and creator payouts.

Callers: Marketplace/creator API routers and marketplace_worker.
Constraints: Only listing owner may mutate a listing; submitter cannot self-review.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.listing import ListingModel, ListingVersionModel
from packages.db.models.payout import CreatorBalanceModel, PayoutModel
from packages.db.models.review_rating import ListingReviewModel
from packages.db.models.submission import SubmissionModel
from packages.db.repositories.base import BaseRepo


class MarketplaceRepository:
    """Async repository for marketplace catalog, submissions, reviews, and payouts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_listing(self, **fields: Any) -> ListingModel:
        """Create a new marketplace listing owned by `owner`."""
        slug = str(fields["slug"])
        if await self.get_listing_by_slug(slug) is not None:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Listing slug '{slug}' exists.")
        return await BaseRepo(self.session, ListingModel).add(
            ListingModel(
                id=new_ulid(),
                type=fields["listing_type"],
                owner=fields["owner"],
                slug=slug,
                title=fields["title"],
                status="draft",
                visibility=fields.get("visibility", "public"),
                pricing_model=fields.get("pricing_model", "free"),
                price_amount=fields.get("price_amount", Decimal("0.00")),
                currency=fields.get("currency", "usd"),
                latest_version="0.1.0",
            )
        )

    async def get_listing_by_id(self, listing_id: str) -> ListingModel | None:
        """Return a listing by primary key ID or None."""
        return await BaseRepo(self.session, ListingModel).get(listing_id)

    async def get_listing_by_slug(self, slug: str) -> ListingModel | None:
        """Return a listing by unique slug or None."""
        return await self.session.scalar(
            select(ListingModel).where(ListingModel.slug == slug)
        )

    async def list_listings(
        self,
        *,
        listing_type: str | None = None,
        status: str | None = None,
        owner: str | None = None,
        limit: int = 50,
    ) -> list[ListingModel]:
        """List marketplace listings filtered by optional type, status, or owner."""
        stmt = select(ListingModel)
        if listing_type is not None:
            stmt = stmt.where(ListingModel.type == listing_type)
        if status is not None:
            stmt = stmt.where(ListingModel.status == status)
        if owner is not None:
            stmt = stmt.where(ListingModel.owner == owner)
        stmt = stmt.order_by(ListingModel.created_at.desc()).limit(limit)
        res = await self.session.scalars(stmt)
        return list(res.all())

    async def _require_owned_listing(
        self, listing_id: str, actor_id: str, msg: str
    ) -> ListingModel:
        listing = await self.get_listing_by_id(listing_id)
        if listing is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Listing not found.")
        if listing.owner != actor_id:
            raise AppError(ErrorCode.ORG_PERMISSION_DENIED, msg)
        return listing

    async def update_listing(
        self, listing_id: str, *, actor_id: str, **updates: Any
    ) -> ListingModel:
        """Update listing fields only if `actor_id` is the listing owner."""
        listing = await self._require_owned_listing(
            listing_id, actor_id, "Only the listing owner may modify this listing."
        )
        allowed = {
            "title",
            "status",
            "visibility",
            "pricing_model",
            "price_amount",
            "latest_version",
        }
        for key, value in updates.items():
            if key in allowed and value is not None:
                setattr(listing, key, value)
        listing.updated_at = utc_now()
        await self.session.flush()
        return listing

    async def create_version(
        self, *, listing_id: str, actor_id: str, **fields: Any
    ) -> ListingVersionModel:
        """Create an immutable version record for a listing owned by `actor_id`."""
        listing = await self._require_owned_listing(
            listing_id, actor_id, "Only the listing owner may publish versions."
        )
        ver = await BaseRepo(self.session, ListingVersionModel).add(
            ListingVersionModel(
                id=new_ulid(),
                listing_id=listing_id,
                version=fields["version"],
                bundle_key=fields["bundle_key"],
                sha256=fields["sha256"],
                manifest=fields["manifest"],
                status="pending_scan",
            )
        )
        listing.latest_version = str(fields["version"])
        listing.updated_at = utc_now()
        await self.session.flush()
        return ver

    async def create_submission(
        self, *, listing_version_id: str, submitter_id: str
    ) -> SubmissionModel:
        """Create a submission entry for a listing version."""
        return await BaseRepo(self.session, SubmissionModel).add(
            SubmissionModel(
                id=new_ulid(),
                listing_version_id=listing_version_id,
                submitter_id=submitter_id,
                scan_result={},
                decision="pending_scan",
            )
        )

    async def review_submission(
        self,
        submission_id: str,
        *,
        reviewer_id: str,
        decision: str,
        reason: str | None = None,
    ) -> SubmissionModel:
        """Record human review decision while forbidding self-review."""
        sub = await BaseRepo(self.session, SubmissionModel).get(submission_id)
        if sub is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Submission not found.")
        if sub.submitter_id == reviewer_id:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                "Submitter cannot review their own submission.",
            )
        sub.reviewer = reviewer_id
        sub.decision = decision
        sub.reason = reason
        sub.updated_at = utc_now()
        await self.session.flush()
        return sub

    async def add_review(
        self,
        *,
        listing_id: str,
        user_id: str,
        rating: int,
        body: str = "",
    ) -> ListingReviewModel:
        """Create or update a user's review for a listing (unique per listing+user)."""
        if rating < 1 or rating > 5:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Rating must be between 1 and 5."
            )
        existing = await self.session.scalar(
            select(ListingReviewModel).where(
                ListingReviewModel.listing_id == listing_id,
                ListingReviewModel.user_id == user_id,
            )
        )
        if existing is not None:
            existing.rating = rating
            existing.body = body
            await self.session.flush()
            return existing
        return await BaseRepo(self.session, ListingReviewModel).add(
            ListingReviewModel(
                id=new_ulid(),
                listing_id=listing_id,
                user_id=user_id,
                rating=rating,
                body=body,
            )
        )

    async def list_reviews(
        self, listing_id: str, *, limit: int = 50
    ) -> list[ListingReviewModel]:
        """List reviews for a listing ordered newest first."""
        return await BaseRepo(self.session, ListingReviewModel).list(
            ListingReviewModel.listing_id == listing_id,
            order_by=(ListingReviewModel.created_at.desc(),),
            limit=limit,
        )

    async def get_or_create_balance(
        self, owner: str, *, currency: str = "usd"
    ) -> CreatorBalanceModel:
        """Fetch or initialize a creator's balance record."""
        bal = await self.session.scalar(
            select(CreatorBalanceModel).where(
                CreatorBalanceModel.owner == owner,
                CreatorBalanceModel.currency == currency,
            )
        )
        if bal is not None:
            return bal
        return await BaseRepo(self.session, CreatorBalanceModel).add(
            CreatorBalanceModel(
                id=new_ulid(),
                owner=owner,
                currency=currency,
                available=Decimal("0.00"),
                pending=Decimal("0.00"),
            )
        )

    async def create_payout(
        self,
        *,
        owner: str,
        amount: Decimal,
        currency: str = "usd",
        kyc_verified: bool = False,
        provider_ref: str = "",
    ) -> PayoutModel:
        """Create a creator payout request."""
        if amount <= Decimal(0):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Payout amount must be positive."
            )
        return await BaseRepo(self.session, PayoutModel).add(
            PayoutModel(
                id=new_ulid(),
                owner=owner,
                amount=amount,
                currency=currency,
                state="pending",
                provider_ref=provider_ref,
                kyc_verified=kyc_verified,
                approvers=[],
            )
        )

    async def list_payouts(
        self, *, owner: str | None = None, limit: int = 50
    ) -> list[PayoutModel]:
        """List payouts optionally filtered by creator owner."""
        stmt = select(PayoutModel)
        if owner is not None:
            stmt = stmt.where(PayoutModel.owner == owner)
        stmt = stmt.order_by(PayoutModel.created_at.desc()).limit(limit)
        res = await self.session.scalars(stmt)
        return list(res.all())


__all__ = ["MarketplaceRepository"]
