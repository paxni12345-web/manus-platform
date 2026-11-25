"""Security tests for SCIM 2.0 bearer authentication and cross-org isolation."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from apps.api.routers.scim import ScimState, ScimTokenRecord, hash_scim_token
from apps.api.routers.scim import router as scim_router
from packages.contracts.errors import AppError


def _setup_multi_org_scim() -> tuple[TestClient, str, str]:
    app = FastAPI()

    @app.exception_handler(AppError)
    async def _on_app_error(_req: object, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status, content={"code": exc.code.value}
        )

    tok_a = "scim_org_a_secret"
    tok_b = "scim_org_b_secret"
    tok_revoked = "scim_org_a_revoked"
    state = ScimState(
        tokens={
            "a": ScimTokenRecord("a", "org_a", hash_scim_token(tok_a)),
            "b": ScimTokenRecord("b", "org_b", hash_scim_token(tok_b)),
            "r": ScimTokenRecord(
                "r", "org_a", hash_scim_token(tok_revoked), revoked_at=datetime.now(UTC)
            ),
        }
    )
    app.state.scim_state = state
    app.include_router(scim_router)
    return TestClient(app), tok_a, tok_b


@pytest.mark.security
def test_scim_rejects_missing_invalid_and_revoked_tokens() -> None:
    """Missing, wrong, or revoked SCIM bearer tokens must return 401."""
    client, _tok_a, _tok_b = _setup_multi_org_scim()

    assert client.get("/scim/v2/Users").status_code == 401
    assert (
        client.get(
            "/scim/v2/Users", headers={"Authorization": "Bearer wrong"}
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/scim/v2/Users", headers={"Authorization": "Bearer scim_org_a_revoked"}
        ).status_code
        == 401
    )


@pytest.mark.security
def test_scim_cross_org_isolation_prevents_read_and_mutation() -> None:
    """Org B's valid SCIM token cannot list, read, or deactivate Org A's users."""
    client, tok_a, tok_b = _setup_multi_org_scim()

    created = client.post(
        "/scim/v2/Users",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"userName": "alice@orga.test", "displayName": "Alice"},
    )
    assert created.status_code == 201
    alice_id = created.json()["id"]

    org_b_list = client.get(
        "/scim/v2/Users", headers={"Authorization": f"Bearer {tok_b}"}
    )
    assert org_b_list.status_code == 200
    assert org_b_list.json()["totalResults"] == 0

    cross_get = client.get(
        f"/scim/v2/Users/{alice_id}",
        headers={"Authorization": f"Bearer {tok_b}"},
    )
    assert cross_get.status_code == 404

    cross_patch = client.patch(
        f"/scim/v2/Users/{alice_id}",
        headers={"Authorization": f"Bearer {tok_b}"},
        json={"Operations": [{"op": "replace", "path": "active", "value": False}]},
    )
    assert cross_patch.status_code == 404
