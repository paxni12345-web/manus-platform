"""Offline integration tests for OIDC SSO login, callback, and enforcement."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.routers.sso import SsoState
from apps.api.routers.sso import router as sso_router
from packages.contracts.common import UserId, new_ulid
from packages.contracts.errors import AppError
from packages.contracts.org import Member, Role
from packages.orgs.sso.enforcement import SsoEnforcementService
from packages.orgs.sso.oidc import (
    OidcConfig,
    exchange_code,
    fetch_discovery,
)


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _make_hs256_id_token(payload: dict[str, object], secret: str) -> str:
    header = _b64u(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    body = _b64u(json.dumps(payload).encode("utf-8"))
    signing_input = f"{header}.{body}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{body}.{_b64u(sig)}"


def _build_sso_app(
    admin_user: AuthenticatedUser, org_id: str
) -> tuple[FastAPI, SsoState]:
    app = FastAPI()
    state = SsoState()
    app.state.sso_state = state
    app.state.org_owners = {org_id: admin_user.id}

    @app.exception_handler(AppError)
    async def _on_app_error(_req: object, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status, content={"code": exc.code.value}
        )

    app.dependency_overrides[get_current_user] = lambda: admin_user
    app.include_router(sso_router)
    return app, state


@pytest.mark.integration
def test_oidc_configure_verify_login_and_callback_flow() -> None:
    """Full OIDC flow: configure -> verify domain -> login redirect -> callback JIT."""
    org_id = new_ulid()
    admin = AuthenticatedUser(
        id=new_ulid(), email="owner@acme.test", name="Owner", role="owner"
    )
    app, state = _build_sso_app(admin, org_id)
    client = TestClient(app)
    secret = "super-secret-hs256-key-for-offline-test"

    put_resp = client.put(
        f"/v1/orgs/{org_id}/sso",
        json={
            "type": "oidc",
            "domain": "acme.test",
            "sso_enforced": True,
            "config": {
                "issuer": "https://idp.acme.test",
                "client_id": "manus-oidc",
                "client_secret": secret,
                "redirect_uri": f"https://app.manus.test/v1/sso/{org_id}/callback",
                "hs256_secret": secret,
            },
        },
    )
    assert put_resp.status_code == 200
    txt_value = put_resp.json()["txt_value"]

    verify_resp = client.post(
        f"/v1/orgs/{org_id}/sso/domain/verify",
        json={"domain": "acme.test", "txt_records": [txt_value]},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["verified"] is True

    login_resp = client.get(f"/v1/sso/{org_id}/login")
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert login_data["type"] == "oidc"
    login_state = login_data["state"]
    nonce = state.pending_oidc[login_state]["nonce"]

    exp = int((datetime.now(UTC) + timedelta(minutes=10)).timestamp())
    id_token = _make_hs256_id_token(
        {
            "sub": "idp-user-42",
            "email": "alice@acme.test",
            "name": "Alice",
            "iss": "https://idp.acme.test",
            "aud": "manus-oidc",
            "nonce": nonce,
            "exp": exp,
            "groups": ["engineering"],
        },
        secret,
    )
    cb_resp = client.get(
        f"/v1/sso/{org_id}/callback",
        params={"id_token": id_token, "state": login_state},
    )
    assert cb_resp.status_code == 200
    body = cb_resp.json()
    assert body["authenticated"] is True
    assert body["auth_method"] == "oidc"
    assert body["email"] == "alice@acme.test"


@pytest.mark.integration
async def test_oidc_discovery_and_code_exchange_with_mock_idp() -> None:
    """Simulated IdP HTTP transport handles discovery and PKCE code exchange."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/.well-known/openid-configuration"):
            return httpx.Response(
                200,
                json={
                    "issuer": "https://idp.acme.test",
                    "authorization_endpoint": "https://idp.acme.test/auth",
                    "token_endpoint": "https://idp.acme.test/token",
                    "jwks_uri": "https://idp.acme.test/jwks.json",
                },
            )
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "tok", "id_token": "jwt"})
        return httpx.Response(404)

    cfg = OidcConfig(
        issuer="https://idp.acme.test",
        client_id="cid",
        client_secret="csec",
        redirect_uri="https://app.manus.test/cb",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        doc = await fetch_discovery("https://idp.acme.test", client=http)
        tokens = await exchange_code(
            doc, cfg, code="auth-code", code_verifier="ver", client=http
        )
    assert doc.token_endpoint == "https://idp.acme.test/token"
    assert tokens["access_token"] == "tok"


@pytest.mark.integration
def test_sso_enforcement_blocks_password_allows_oidc_and_owner_break_glass() -> None:
    """Enforced SSO blocks password login for members; permits OIDC and break-glass."""
    svc = SsoEnforcementService()
    org_id = new_ulid()
    owner = Member(
        org_id=org_id,
        user_id=UserId(new_ulid()),
        role=Role.owner,
        status="active",
    )
    member = Member(
        org_id=org_id,
        user_id=UserId(new_ulid()),
        role=Role.member,
        status="active",
    )
    svc.set_enforced(org_id, owner, True)

    svc.check_login_allowed(org_id, member=member, auth_method="oidc")
    with pytest.raises(AppError):
        svc.check_login_allowed(org_id, member=member, auth_method="password")
    with pytest.raises(AppError):
        svc.check_login_allowed(
            org_id, member=member, auth_method="password", break_glass=True
        )
    svc.check_login_allowed(
        org_id, member=owner, auth_method="password", break_glass=True
    )
