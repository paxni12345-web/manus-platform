"""Unit tests for pre-install permissions disclosure."""

from __future__ import annotations

from packages.contracts.marketplace import Listing, ListingType
from packages.marketplace.permissions_disclosure import build_disclosure


def test_every_manifest_permission_appears_in_disclosure() -> None:
    perms = ("files:read", "network:http", "custom:calendar_sync")
    listing = Listing(
        listing_type=ListingType.connector,
        slug="cal-sync",
        title="Calendar Sync",
        owner_id="creator-1",
        version="2.0.1",
        permissions=perms,
    )
    disclosure = build_disclosure(listing)
    disclosed_scopes = [item.scope for item in disclosure.items]
    assert disclosed_scopes == list(perms)
    for perm in perms:
        assert perm in disclosure.summary_text
