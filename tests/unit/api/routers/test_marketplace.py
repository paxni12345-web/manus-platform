"""Unit tests for marketplace router: IDOR prevention and signature verification."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.marketplace import (
    MarketplaceState,
    compute_bundle_signature,
    router,
)


def _make_client(
    user_id: str, state: MarketplaceState | None = None
) -> tuple[TestClient, MarketplaceState]:
    app = FastAPI()
    register_exception_handlers(app)
    st = state or MarketplaceState()
    app.state.marketplace_state = st
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=user_id, email=f"{user_id}@ex.com", name=user_id, role="user"
    )
    return TestClient(app), st


def test_marketplace_idor_and_install_signature_verification() -> None:
    """Non-owner cannot edit listing; invalid bundle signature is rejected with 403."""
    owner_client, state = _make_client("creator-1")
    create_res = owner_client.post(
        "/v1/marketplace/listings",
        json={
            "listing_type": "skill",
            "slug": "sql-helper",
            "title": "SQL Helper",
            "version": "1.0.0",
            "permissions": ["db:read"],
        },
    )
    assert create_res.status_code == 200
    listing_id = create_res.json()["id"]

    other_client, _ = _make_client("attacker-2", state)
    idor_res = other_client.patch(
        f"/v1/marketplace/{listing_id}",
        json={"title": "Hijacked Title"},
    )
    assert idor_res.status_code == 403

    bad_install = other_client.post(
        f"/v1/marketplace/{listing_id}/install",
        json={
            "bundle_digest": "a" * 32,
            "signature": "0" * 64,
            "permissions_confirmed": True,
        },
    )
    assert bad_install.status_code == 403
    assert bad_install.json()["code"] == "SKILL_SIGNATURE_INVALID"

    valid_sig = compute_bundle_signature(
        listing_id, "1.0.0", "a" * 32, state.signing_secret
    )
    good_install = other_client.post(
        f"/v1/marketplace/{listing_id}/install",
        json={
            "bundle_digest": "a" * 32,
            "signature": valid_sig,
            "permissions_confirmed": True,
        },
    )
    assert good_install.status_code == 200
    assert good_install.json()["installed"] is True
    assert good_install.json()["install_count"] == 1

    rev_res = other_client.post(
        f"/v1/marketplace/{listing_id}/reviews",
        json={"rating": 5, "comment": "Works great"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["verified_install"] is True
