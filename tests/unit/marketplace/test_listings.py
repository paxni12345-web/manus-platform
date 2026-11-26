"""Unit tests for marketplace listing catalog and ownership enforcement."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    ListingType,
    ListingVisibility,
    PricingModel,
)
from packages.marketplace.listings import (
    DuplicateListingError,
    ListingNotFoundError,
    ListingPermissionError,
    ListingStore,
)


def _sample_listing(
    *,
    slug: str = "thai-tax-skill",
    owner_id: str = "creator-1",
    listing_type: ListingType = ListingType.skill,
    status: ListingStatus = ListingStatus.published,
) -> Listing:
    return Listing(
        listing_type=listing_type,
        slug=slug,
        title="Thai Tax Helper",
        owner_id=owner_id,
        version="1.0.0",
        pricing_model=PricingModel.one_time,
        price_amount=Decimal("19.00"),
        visibility=ListingVisibility.public,
        status=status,
    )


def test_create_get_and_filter_listings() -> None:
    store = ListingStore()
    l1 = store.create(_sample_listing(slug="skill-a", listing_type=ListingType.skill))
    l2 = store.create(
        _sample_listing(
            slug="conn-b",
            owner_id="creator-2",
            listing_type=ListingType.connector,
            status=ListingStatus.draft,
        )
    )

    assert store.get(l1.id) == l1
    assert store.get_by_slug("conn-b") == l2
    assert store.filter_listings(listing_type=ListingType.skill) == [l1]
    assert store.filter_listings(status=ListingStatus.draft) == [l2]
    assert store.filter_listings(owner_id="creator-2") == [l2]
    assert store.filter_listings(query="thai") == [l1, l2]


def test_non_owner_cannot_edit_listing() -> None:
    store = ListingStore()
    listing = store.create(_sample_listing(owner_id="creator-1"))

    with pytest.raises(ListingPermissionError):
        store.update(listing.id, actor_id="attacker-2", title="Hijacked")

    updated = store.update(listing.id, actor_id="creator-1", title="Updated Title")
    assert updated.title == "Updated Title"
    assert store.get(listing.id).title == "Updated Title"


def test_duplicate_and_missing_listing_errors() -> None:
    store = ListingStore()
    store.create(_sample_listing(slug="unique-slug"))
    with pytest.raises(DuplicateListingError):
        store.create(_sample_listing(slug="unique-slug"))
    with pytest.raises(ListingNotFoundError):
        store.get("missing-id")
