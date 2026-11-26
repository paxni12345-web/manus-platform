"""Unit tests for MarketplaceRepository owner-only mutations and CRUD."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.listing import ListingModel, ListingVersionModel  # noqa: F401
from packages.db.models.payout import CreatorBalanceModel, PayoutModel  # noqa: F401
from packages.db.models.review_rating import ListingReviewModel  # noqa: F401
from packages.db.models.submission import SubmissionModel  # noqa: F401
from packages.db.repositories.marketplace_repo import MarketplaceRepository


@pytest.mark.asyncio
async def test_marketplace_repo_owner_only_update_and_crud() -> None:
    """Only the listing owner can edit a listing or publish versions."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = MarketplaceRepository(session)
            listing = await repo.create_listing(
                listing_type="skill",
                owner="creator-1",
                slug="csv-analyzer",
                title="CSV Analyzer",
                pricing_model="one_time",
                price_amount=Decimal("19.00"),
            )

            with pytest.raises(AppError) as non_owner_exc:
                await repo.update_listing(
                    listing.id, actor_id="attacker-2", title="Hijacked"
                )
            assert non_owner_exc.value.code == ErrorCode.ORG_PERMISSION_DENIED

            updated = await repo.update_listing(
                listing.id, actor_id="creator-1", title="CSV Analyzer Pro"
            )
            assert updated.title == "CSV Analyzer Pro"

            ver = await repo.create_version(
                listing_id=listing.id,
                actor_id="creator-1",
                version="1.0.0",
                bundle_key="bundles/csv/1.0.0.tar.gz",
                sha256="a" * 64,
                manifest={"permissions": ["files:read"]},
            )
            sub = await repo.create_submission(
                listing_version_id=ver.id, submitter_id="creator-1"
            )
            with pytest.raises(AppError) as self_rev:
                await repo.review_submission(
                    sub.id, reviewer_id="creator-1", decision="approved"
                )
            assert self_rev.value.code == ErrorCode.ORG_PERMISSION_DENIED

            await repo.add_review(
                listing_id=listing.id, user_id="buyer-1", rating=5, body="Great tool"
            )
            reviews = await repo.list_reviews(listing.id)
            assert len(reviews) == 1
            assert reviews[0].rating == 5

            payout = await repo.create_payout(
                owner="creator-1", amount=Decimal("15.00"), kyc_verified=True
            )
            assert payout.state == "pending"
            await session.commit()
    finally:
        await close_engine(engine)
