"""Constant-time Bearer/HMAC authentication helpers for the sandbox tool-server.

Callers: Toolserver app assembly and protected routers (shell, files, browser, etc.).
Constraints: ADR-003 forbids importing packages.db or packages.config.secrets.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib
import time
from collections.abc import Callable
from typing import Any

from packages.sandbox.toolserver.config import ToolServerConfig


def extract_bearer_token(header_value: str | None) -> str | None:
    """Extract raw token from an Authorization header value."""
    if not header_value:
        return None
    raw = header_value.strip()
    if raw.lower().startswith("bearer "):
        token = raw[7:].strip()
        return token or None
    return raw or None


def sign_toolserver_token(
    secret: str, sandbox_id: str, ttl_s: int = 300, *, now_s: int | None = None
) -> str:
    """Create a short-lived HMAC-SHA256 bearer token (v1.<exp>.<id>.<sig>)."""
    if not secret:
        raise ValueError("secret must not be empty")
    issued = int(time.time()) if now_s is None else now_s
    exp = issued + max(1, ttl_s)
    payload = f"v1.{exp}.{sandbox_id}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256)
    return f"{payload}.{sig.hexdigest()}"


def verify_toolserver_token(
    token: str | None, expected_secret: str, *, now_s: int | None = None
) -> bool:
    """Validate static or v1-signed bearer token via constant-time compare_digest."""
    if not token or not expected_secret:
        return False
    if hmac.compare_digest(token, expected_secret):
        return True
    parts = token.split(".")
    if len(parts) != 4 or parts[0] != "v1" or not parts[1].isdigit():
        return False
    exp = int(parts[1])
    current = int(time.time()) if now_s is None else now_s
    if current > exp:
        return False
    payload = ".".join(parts[:3])
    expected_sig = hmac.new(
        expected_secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(parts[3], expected_sig)


def build_auth_dependency(config: ToolServerConfig) -> Callable[..., Any]:
    """Create a FastAPI dependency validating Authorization header against config."""
    fastapi = importlib.import_module("fastapi")
    http_exception = fastapi.HTTPException

    async def _require_auth(request: Any) -> None:
        header_val = request.headers.get(config.auth_header)
        token = extract_bearer_token(header_val)
        if not verify_toolserver_token(token, config.auth_token):
            raise http_exception(
                status_code=401,
                detail="Invalid or missing tool-server bearer token",
                headers={"WWW-Authenticate": "Bearer"},
            )

    _require_auth.__annotations__["request"] = fastapi.Request
    return _require_auth


__all__ = [
    "build_auth_dependency",
    "extract_bearer_token",
    "sign_toolserver_token",
    "verify_toolserver_token",
]
