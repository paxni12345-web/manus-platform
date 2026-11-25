"""Unit tests for SIEM router: secret is never returned on read."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.siem import SiemState, router


def test_siem_secret_never_returned_on_read() -> None:
    """Write-only SIEM secret is omitted from PUT, GET, and PATCH responses."""
    app = FastAPI()
    register_exception_handlers(app)
    app.state.siem_state = SiemState()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-1", email="admin@ex.com", name="Admin", role="admin"
    )
    client = TestClient(app)

    secret = "hec-token-ultra-secret-9999"
    put_res = client.put(
        "/v1/orgs/org-1/siem",
        json={
            "siem_type": "splunk_hec",
            "endpoint": "https://splunk.example.com/services/collector",
            "secret": secret,
        },
    )
    assert put_res.status_code == 200
    assert secret not in put_res.text
    cfg_id = put_res.json()["id"]

    get_res = client.get("/v1/orgs/org-1/siem")
    assert get_res.status_code == 200
    assert secret not in get_res.text
    assert get_res.json()["items"][0]["secret_configured"] is True

    patch_res = client.patch(f"/v1/orgs/org-1/siem/{cfg_id}", json={"enabled": False})
    assert patch_res.status_code == 200
    assert patch_res.json()["enabled"] is False
    assert secret not in patch_res.text
