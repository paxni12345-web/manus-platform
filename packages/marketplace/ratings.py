"""Verified-user ratings and reviews with duplicate prevention."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.marketplace import Review


class ReviewEligibilityError(PermissionError):
    """Raised when an unverified or inactive user attempts to submit a review."""


class DuplicateReviewError(ValueError):
    """Raised when the same author attempts to submit a duplicate review."""


@dataclass
class RatingService:
    """Manages verified marketplace reviews and computes aggregate listing ratings."""

    min_usage_events: int = 3
    _reviews: dict[str, dict[str, Review]] = field(default_factory=dict)

    def submit_review(self, review: Review) -> Review:
        """Accept a review only from a verified installer meeting usage threshold."""
        if not review.verified_install:
            raise ReviewEligibilityError(
                "Only users with a verified installation can submit a review."
            )
        if review.usage_events < self.min_usage_events:
            raise ReviewEligibilityError(
                f"At least {self.min_usage_events} usage events required to review."
            )
        by_author = self._reviews.setdefault(review.listing_id, {})
        if review.author_id in by_author:
            raise DuplicateReviewError(
                f"Author {review.author_id} already reviewed {review.listing_id}."
            )
        by_author[review.author_id] = review
        return review

    def list_reviews(self, listing_id: str) -> list[Review]:
        """Return all accepted reviews for a listing."""
        return list(self._reviews.get(listing_id, {}).values())

    def average_rating(self, listing_id: str) -> Decimal:
        """Compute rounded average rating (0.00 when no reviews exist)."""
        reviews = self.list_reviews(listing_id)
        if not reviews:
            return Decimal("0.00")
        total = sum(r.rating for r in reviews)
        avg = Decimal(total) / Decimal(len(reviews))
        return avg.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
