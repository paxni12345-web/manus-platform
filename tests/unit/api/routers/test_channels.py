"""Unit tests for apps/api/routers/channels.py (IDOR + re-auth for credentials)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.channels import router


def test_channels_router_idor_and_reauth_for_credential_change() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    current_user = {"user": AuthenticatedUser(id="user_a", email="a@test", name="A")}
    app.dependency_overrides[get_current_user] = lambda: current_user["user"]
    client = TestClient(app)

    r1 = client.put(
        "/v1/channels/configs",
        json={
            "channel": "line_oa",
            "enabled": True,
            "credentials_ref": "vault://channels/line_oa/v1",
        },
    )
    assert r1.status_code == 200

    # Changing credentials_ref without X-Reauth-Token must fail with 401
    r2 = client.put(
        "/v1/channels/configs",
        json={
            "channel": "line_oa",
            "enabled": True,
            "credentials_ref": "vault://channels/line_oa/v2",
        },
    )
    assert r2.status_code == 401

    # With X-Reauth-Token, credential update succeeds
    r3 = client.put(
        "/v1/channels/configs",
        headers={"X-Reauth-Token": "reauth-ok"},
        json={
            "channel": "line_oa",
            "enabled": True,
            "credentials_ref": "vault://channels/line_oa/v2",
        },
    )
    assert r3.status_code == 200

    # IDOR check: user_b must not see user_a's configs
    current_user["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    r_list = client.get("/v1/channels/configs")
    assert r_list.status_code == 200
    assert r_list.json()["configs"] == []

    r_link = client.post("/v1/channels/line_oa/link")
    assert r_link.status_code == 200
    assert len(r_link.json()["code"]) == 8

    r_health = client.get("/v1/channels/line_oa/health")
    assert r_health.status_code == 200
    assert r_health.json()["configured"] is False
