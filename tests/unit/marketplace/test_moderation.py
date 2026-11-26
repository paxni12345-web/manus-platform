"""Unit tests for moderation suspension and immediate search removal."""

from __future__ import annotations

from packages.contracts.marketplace import Listing, ListingStatus, ListingType
from packages.marketplace.listings import ListingStore
from packages.marketplace.moderation import ModerationService
from packages.marketplace.search import search_listings


def test_suspended_listing_disappears_from_search_immediately() -> None:
    store = ListingStore()
    listing = store.create(
        Listing(
            listing_type=ListingType.skill,
            slug="thai-vat-helper",
            title="Thai VAT Helper",
            owner_id="creator-1",
            version="1.0.0",
            status=ListingStatus.published,
        )
    )
    mod = ModerationService(listings=store)

    assert len(search_listings(store, query="ภาษี")) == 1

    report = mod.file_report(
        listing_id=listing.id,
        reporter_id="user-9",
        category="policy_violation",
        details="Misleading behavior",
    )
    assert len(mod.open_reports()) == 1

    suspended = mod.suspend_listing(
        listing.id, moderator_id="mod-1", reason="Confirmed policy violation"
    )
    assert suspended.status == ListingStatus.suspended
    assert search_listings(store, query="ภาษี") == []
    assert search_listings(store, query="VAT") == []
    assert mod.open_reports() == []
    assert report.id not in {r.id for r in mod.open_reports()}
