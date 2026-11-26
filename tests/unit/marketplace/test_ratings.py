"""Unit tests for verified marketplace ratings and duplicate prevention."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.marketplace import Review
from packages.marketplace.ratings import (
    DuplicateReviewError,
    RatingService,
    ReviewEligibilityError,
)


def test_unverified_or_low_usage_cannot_review() -> None:
    svc = RatingService(min_usage_events=3)
    with pytest.raises(ReviewEligibilityError):
        svc.submit_review(
            Review(
                listing_id="lst-1",
                author_id="u1",
                rating=5,
                verified_install=False,
                usage_events=10,
            )
        )
    with pytest.raises(ReviewEligibilityError):
        svc.submit_review(
            Review(
                listing_id="lst-1",
                author_id="u2",
                rating=4,
                verified_install=True,
                usage_events=1,
            )
        )


def test_duplicate_review_not_counted() -> None:
    svc = RatingService(min_usage_events=2)
    svc.submit_review(
        Review(
            listing_id="lst-1",
            author_id="u1",
            rating=5,
            verified_install=True,
            usage_events=5,
        )
    )
    with pytest.raises(DuplicateReviewError):
        svc.submit_review(
            Review(
                listing_id="lst-1",
                author_id="u1",
                rating=1,
                verified_install=True,
                usage_events=6,
            )
        )
    assert len(svc.list_reviews("lst-1")) == 1
    assert svc.average_rating("lst-1") == Decimal("5.00")
