"""Unit tests for apps/api/routers/scim.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.scim import ScimState, ScimTokenRecord, hash_scim_token, router


def test_scim_router_rejects_invalid_token_and_revokes_session_on_deactivate() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    raw_token = "scim-secret-token-xyz"
    state = ScimState(
        tokens={
            "t1": ScimTokenRecord(
                token_id="t1",
                org_id="org-1",
                token_hash=hash_scim_token(raw_token),
            )
        }
    )
    app.state.scim_state = state
    client = TestClient(app)

    # Missing or wrong bearer token -> 401
    assert client.get("/scim/v2/Users").status_code == 401
    assert (
        client.get(
            "/scim/v2/Users", headers={"Authorization": "Bearer wrong-token"}
        ).status_code
        == 401
    )

    headers = {"Authorization": f"Bearer {raw_token}"}
    created = client.post(
        "/scim/v2/Users",
        headers=headers,
        json={"userName": "alice@acme.com", "displayName": "Alice"},
    )
    assert created.status_code == 201
    user_id = created.json()["id"]

    state.service.register_session(user_id, "sess-1")
    assert state.service.is_session_active(user_id, "sess-1")

    patched = client.patch(
        f"/scim/v2/Users/{user_id}",
        headers=headers,
        json={"Operations": [{"op": "replace", "path": "active", "value": False}]},
    )
    assert patched.status_code == 200
    assert patched.json()["active"] is False
    assert not state.service.is_session_active(user_id, "sess-1")
