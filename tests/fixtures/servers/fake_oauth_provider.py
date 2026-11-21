"""In-process fake OAuth2 provider (authorize, token, refresh, revoke, expiry)."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class TokenRecord(BaseModel):
    """Issued OAuth token state."""

    access_token: str
    refresh_token: str
    scope: str
    expired: bool = False
    revoked: bool = False


class FakeOAuthState:
    """Mutable state store for the fake OAuth provider."""

    def __init__(self) -> None:
        self.codes: dict[str, str] = {}
        self.tokens: dict[str, TokenRecord] = {}
        self.refresh_map: dict[str, str] = {}

    def expire_token(self, access_token: str) -> None:
        """Mark an access token as expired for testing refresh flows."""
        if access_token in self.tokens:
            self.tokens[access_token].expired = True


def create_fake_oauth_app(
    state: FakeOAuthState | None = None,
) -> tuple[FastAPI, FakeOAuthState]:
    """Build a FastAPI fake OAuth2 server for integration and eval tests."""
    st = state or FakeOAuthState()
    app = FastAPI(title="FakeOAuthProvider")

    @app.get("/oauth/authorize")
    def authorize(
        client_id: str, redirect_uri: str, scope: str = "read"
    ) -> dict[str, Any]:
        code = f"code_{secrets.token_hex(6)}"
        st.codes[code] = scope
        return {
            "code": code,
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": scope,
        }

    @app.post("/oauth/token")
    def token(
        grant_type: str, code: str = "", refresh_token: str = ""
    ) -> dict[str, Any]:
        if grant_type == "authorization_code":
            if code not in st.codes:
                raise HTTPException(status_code=400, detail="invalid_grant")
            scope = st.codes.pop(code)
            acc = f"acc_{secrets.token_hex(8)}"
            ref = f"ref_{secrets.token_hex(8)}"
            rec = TokenRecord(access_token=acc, refresh_token=ref, scope=scope)
            st.tokens[acc] = rec
            st.refresh_map[ref] = acc
            return {
                "access_token": acc,
                "refresh_token": ref,
                "token_type": "Bearer",
                "scope": scope,
                "expires_in": 3600,
            }
        if grant_type == "refresh_token":
            old_acc = st.refresh_map.get(refresh_token)
            if not old_acc or st.tokens[old_acc].revoked:
                raise HTTPException(status_code=401, detail="invalid_refresh_token")
            scope = st.tokens[old_acc].scope
            new_acc = f"acc_{secrets.token_hex(8)}"
            rec = TokenRecord(
                access_token=new_acc, refresh_token=refresh_token, scope=scope
            )
            st.tokens[new_acc] = rec
            st.refresh_map[refresh_token] = new_acc
            return {
                "access_token": new_acc,
                "refresh_token": refresh_token,
                "token_type": "Bearer",
                "scope": scope,
                "expires_in": 3600,
            }
        raise HTTPException(status_code=400, detail="unsupported_grant_type")

    @app.post("/oauth/revoke")
    def revoke(token: str) -> dict[str, bool]:
        if token in st.tokens:
            st.tokens[token].revoked = True
        if token in st.refresh_map:
            st.tokens[st.refresh_map[token]].revoked = True
        return {"revoked": True}

    @app.get("/oauth/introspect")
    def introspect(token: str) -> dict[str, Any]:
        rec = st.tokens.get(token)
        active = bool(rec and not rec.expired and not rec.revoked)
        return {"active": active, "scope": rec.scope if rec else ""}

    return app, st
