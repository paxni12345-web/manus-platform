"""Unit tests for creator router: creators only see their own listings and payouts."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.creator import CreatorState, router
from packages.contracts.marketplace import Listing, ListingType


def _make_client(user_id: str, state: CreatorState) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.state.creator_state = state
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=user_id, email=f"{user_id}@ex.com", name=user_id
    )
    return TestClient(app)


def test_creator_sees_only_own_listings_submissions_and_payouts() -> None:
    """Creator B cannot see Creator A's listings/payouts or submit for A's listing."""
    state = CreatorState()
    l_a = Listing(
        id="lst-a",
        listing_type=ListingType.skill,
        slug="alpha",
        title="Alpha",
        owner_id="creator-a",
        version="1.0.0",
    )
    l_b = Listing(
        id="lst-b",
        listing_type=ListingType.template,
        slug="beta",
        title="Beta",
        owner_id="creator-b",
        version="1.0.0",
    )
    state.listings[l_a.id] = l_a
    state.listings[l_b.id] = l_b

    client_a = _make_client("creator-a", state)
    client_b = _make_client("creator-b", state)

    res_a = client_a.get("/v1/creator/listings")
    assert res_a.status_code == 200
    assert [i["id"] for i in res_a.json()["items"]] == ["lst-a"]

    cross_sub = client_b.post(
        "/v1/creator/submissions",
        json={"listing_id": "lst-a", "version": "1.0.1", "artifact_hash": "b" * 32},
    )
    assert cross_sub.status_code == 403

    payout_a = client_a.post(
        "/v1/creator/payouts",
        json={
            "period": "2026-11",
            "gross_amount": str(Decimal("100.00")),
            "platform_fee": str(Decimal("15.00")),
            "refund_holdback": str(Decimal("5.00")),
        },
    )
    assert payout_a.status_code == 200
    assert Decimal(payout_a.json()["net_amount"]) == Decimal("80.00")

    res_payouts_b = client_b.get("/v1/creator/payouts")
    assert res_payouts_b.status_code == 200
    assert res_payouts_b.json()["count"] == 0
