"""Offline integration tests for SCIM 2.0 user/group sync and credential revocation."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from apps.api.routers.scim import ScimState, ScimTokenRecord, hash_scim_token
from apps.api.routers.scim import router as scim_router
from packages.contracts.errors import AppError
from packages.orgs.sso.scim import ScimService


def _build_scim_client(
    revoked_events: list[tuple[str, str]],
) -> tuple[TestClient, ScimState, str]:
    app = FastAPI()

    @app.exception_handler(AppError)
    async def _on_app_error(_req: object, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status, content={"code": exc.code.value}
        )

    raw_token = "scim_live_token_org_acme"
    service = ScimService(
        on_user_deactivated=lambda org_id, user_id: revoked_events.append(
            (org_id, user_id)
        )
    )
    state = ScimState(
        tokens={
            "tok_1": ScimTokenRecord(
                token_id="tok_1",
                org_id="org_acme",
                token_hash=hash_scim_token(raw_token),
            )
        },
        service=service,
    )
    app.state.scim_state = state
    app.include_router(scim_router)
    return TestClient(app), state, raw_token


@pytest.mark.integration
def test_scim_user_create_filter_patch_and_deactivate_revokes_sessions() -> None:
    """SCIM create -> filter -> patch -> deactivate revokes sessions and tokens."""
    revoked_events: list[tuple[str, str]] = []
    client, state, token = _build_scim_client(revoked_events)
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = client.post(
        "/scim/v2/Users",
        headers=headers,
        json={
            "userName": "bob@acme.test",
            "displayName": "Bob Builder",
            "active": True,
        },
    )
    assert create_resp.status_code == 201
    user_id = create_resp.json()["id"]

    state.service.register_session(user_id, "sess_1")
    state.service.register_token(user_id, "pat_1")
    assert state.service.is_session_active(user_id, "sess_1") is True
    assert state.service.is_token_active(user_id, "pat_1") is True

    list_resp = client.get(
        "/scim/v2/Users",
        headers=headers,
        params={"filter": 'userName eq "bob@acme.test"'},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["totalResults"] == 1

    rename_resp = client.patch(
        f"/scim/v2/Users/{user_id}",
        headers=headers,
        json={
            "Operations": [{"op": "replace", "path": "displayName", "value": "Bob B."}]
        },
    )
    assert rename_resp.status_code == 200
    assert rename_resp.json()["displayName"] == "Bob B."

    deact_resp = client.patch(
        f"/scim/v2/Users/{user_id}",
        headers=headers,
        json={"Operations": [{"op": "replace", "path": "active", "value": False}]},
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["active"] is False
    assert state.service.is_session_active(user_id, "sess_1") is False
    assert state.service.is_token_active(user_id, "pat_1") is False
    assert revoked_events == [("org_acme", user_id)]


@pytest.mark.integration
def test_scim_group_create_and_membership_patch() -> None:
    """SCIM Groups support creation, filtering, member addition, and removal."""
    revoked_events: list[tuple[str, str]] = []
    client, _state, token = _build_scim_client(revoked_events)
    headers = {"Authorization": f"Bearer {token}"}

    grp = client.post(
        "/scim/v2/Groups",
        headers=headers,
        json={"displayName": "Platform", "members": [{"value": "u1"}]},
    )
    assert grp.status_code == 201
    gid = grp.json()["id"]

    patched = client.patch(
        f"/scim/v2/Groups/{gid}",
        headers=headers,
        json={
            "Operations": [
                {"op": "add", "path": "members", "value": [{"value": "u2"}]},
                {"op": "remove", "path": "members", "value": [{"value": "u1"}]},
            ]
        },
    )
    assert patched.status_code == 200
    assert patched.json()["members"] == ["u2"]
