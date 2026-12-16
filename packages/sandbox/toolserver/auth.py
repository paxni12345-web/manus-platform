"""Constant-time Bearer/HMAC authentication helpers for the sandbox tool-server.

Callers: Toolserver app assembly and protected routers (shell, files, browser, etc.).
Constraints: ADR-003 forbids importing packages.db or packages.config.secrets.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
import json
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


def verify_sbx1_token(
    token: str | None,
    expected_secret: str,
    *,
    sandbox_id: str = "",
    now_s: int | None = None,
    clock_skew_s: int = 5,
) -> bool:
    """Validate host-minted `sbx1.<body>.<sig>` token signed with the sandbox secret."""
    if not token or not expected_secret:
        return False
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != "sbx1":
        return False
    pad = "=" * ((4 - (len(parts[1]) % 4)) % 4)
    try:
        raw = base64.urlsafe_b64decode((parts[1] + pad).encode("ascii"))
    except Exception:
        return False
    mac = hmac.new(
        expected_secret.encode("utf-8"),
        f"sbx1.{parts[1]}".encode("ascii"),
        hashlib.sha256,
    ).digest()
    expected_sig = base64.urlsafe_b64encode(mac).decode("ascii").rstrip("=")
    if not hmac.compare_digest(parts[2], expected_sig):
        return False
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        return False
    if not isinstance(data, dict) or data.get("v") != 1:
        return False
    sid, iat, exp = data.get("sid"), data.get("iat"), data.get("exp")
    if (
        not isinstance(sid, str)
        or not sid
        or not isinstance(iat, int)
        or not isinstance(exp, int)
    ):
        return False
    if sandbox_id and not hmac.compare_digest(sid, sandbox_id):
        return False
    current = int(time.time()) if now_s is None else now_s
    return current <= exp + max(0, clock_skew_s)


def verify_toolserver_token(
    token: str | None,
    expected_secret: str,
    *,
    now_s: int | None = None,
    sandbox_id: str = "",
) -> bool:
    """Validate static, v1-signed, or host-minted sbx1 bearer tokens."""
    if not token or not expected_secret:
        return False
    if hmac.compare_digest(token, expected_secret):
        return True
    if token.startswith("sbx1."):
        return verify_sbx1_token(
            token, expected_secret, sandbox_id=sandbox_id, now_s=now_s
        )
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
        if not verify_toolserver_token(
            token, config.auth_token, sandbox_id=config.sandbox_id
        ):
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
    "verify_sbx1_token",
    "verify_toolserver_token",
]
