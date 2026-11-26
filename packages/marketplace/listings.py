"""Marketplace listing catalog, ownership enforcement, and filtering."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    ListingType,
    ListingVisibility,
    PricingModel,
)


class ListingNotFoundError(KeyError):
    """Raised when a marketplace listing ID cannot be found."""


class ListingPermissionError(PermissionError):
    """Raised when a non-owner attempts to modify a listing."""


class DuplicateListingError(ValueError):
    """Raised when creating a listing with an existing ID or slug."""


@dataclass
class ListingStore:
    """In-memory catalog store for marketplace listings."""

    _by_id: dict[str, Listing] = field(default_factory=dict)
    _slug_to_id: dict[str, str] = field(default_factory=dict)

    def create(self, listing: Listing) -> Listing:
        """Register a new listing, rejecting duplicate IDs or slugs."""
        if listing.id in self._by_id:
            raise DuplicateListingError(f"Listing ID already exists: {listing.id}")
        if listing.slug in self._slug_to_id:
            raise DuplicateListingError(f"Listing slug already exists: {listing.slug}")
        self._by_id[listing.id] = listing
        self._slug_to_id[listing.slug] = listing.id
        return listing

    def get(self, listing_id: str) -> Listing:
        """Fetch a listing by ID or raise ListingNotFoundError."""
        listing = self._by_id.get(listing_id)
        if listing is None:
            raise ListingNotFoundError(f"Listing not found: {listing_id}")
        return listing

    def get_by_slug(self, slug: str) -> Listing:
        """Fetch a listing by slug or raise ListingNotFoundError."""
        listing_id = self._slug_to_id.get(slug)
        if listing_id is None:
            raise ListingNotFoundError(f"Listing slug not found: {slug}")
        return self.get(listing_id)

    def update(self, listing_id: str, actor_id: str, **updates: Any) -> Listing:
        """Update listing fields if and only if actor_id is the owner."""
        existing = self.get(listing_id)
        if existing.owner_id != actor_id:
            raise ListingPermissionError(
                f"Actor {actor_id} cannot modify listing owned by {existing.owner_id}"
            )
        new_slug = updates.get("slug")
        if (
            isinstance(new_slug, str)
            and new_slug != existing.slug
            and new_slug in self._slug_to_id
        ):
            raise DuplicateListingError(f"Listing slug already exists: {new_slug}")

        updated = existing.model_copy(update=updates)
        Listing.model_validate(updated.model_dump())

        if updated.slug != existing.slug:
            del self._slug_to_id[existing.slug]
            self._slug_to_id[updated.slug] = updated.id
        self._by_id[listing_id] = updated
        return updated

    def set_status(self, listing_id: str, status: ListingStatus) -> Listing:
        """System-level status transition (submission, moderation, withdrawal)."""
        existing = self.get(listing_id)
        updated = existing.model_copy(update={"status": status})
        self._by_id[listing_id] = updated
        return updated

    def filter_listings(
        self,
        *,
        listing_type: ListingType | None = None,
        visibility: ListingVisibility | None = None,
        status: ListingStatus | None = None,
        owner_id: str | None = None,
        pricing_model: PricingModel | None = None,
        query: str | None = None,
    ) -> list[Listing]:
        """Return listings matching all provided filter criteria."""
        needle = query.strip().lower() if query else ""
        results: list[Listing] = []
        for item in self._by_id.values():
            if listing_type is not None and item.listing_type != listing_type:
                continue
            if visibility is not None and item.visibility != visibility:
                continue
            if status is not None and item.status != status:
                continue
            if owner_id is not None and item.owner_id != owner_id:
                continue
            if pricing_model is not None and item.pricing_model != pricing_model:
                continue
            if (
                needle
                and needle not in item.title.lower()
                and needle not in item.slug.lower()
            ):
                continue
            results.append(item)
        return results
