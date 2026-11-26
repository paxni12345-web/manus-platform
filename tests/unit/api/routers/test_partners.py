"""Unit tests for partners router: API key cannot access another partner."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.partners import PartnerState, router
from packages.contracts.marketplace import PartnerAccount


def test_partner_key_cannot_cross_partner_boundary() -> None:
    """Partner A's API key is rejected with 403 when accessing Partner B."""
    app = FastAPI()
    register_exception_handlers(app)
    state = PartnerState()
    state.partners["p-a"] = PartnerAccount(id="p-a", org_id="org-pa", name="Partner A")
    state.partners["p-b"] = PartnerAccount(id="p-b", org_id="org-pb", name="Partner B")
    state.api_keys["key-alpha"] = "p-a"
    state.api_keys["key-beta"] = "p-b"
    state.partner_orgs["p-a"] = ["child-1"]
    state.partner_orgs["p-b"] = ["child-2"]
    app.state.partner_state = state
    app.include_router(router)

    client = TestClient(app)

    own_res = client.get(
        "/v1/partners/p-a/orgs", headers={"X-Partner-Key": "key-alpha"}
    )
    assert own_res.status_code == 200
    assert own_res.json()["org_ids"] == ["child-1"]

    cross_res = client.get(
        "/v1/partners/p-b/orgs", headers={"X-Partner-Key": "key-alpha"}
    )
    assert cross_res.status_code == 403

    cross_theme = client.put(
        "/v1/partners/p-b/theme",
        headers={"X-Partner-Key": "key-alpha"},
        json={
            "brand_name": "Evil",
            "logo_url": "https://ex.com/logo.png",
            "primary_hex": "#112233",
            "background_hex": "#FFFFFF",
            "text_hex": "#111111",
        },
    )
    assert cross_theme.status_code == 403
