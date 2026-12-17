"""Per-sandbox HMAC bearer token minting and strict binding verification (ADR-005).

Callers: SandboxManager, ToolServerClient auth injection, and token unit tests.
Constraints: Binds tokens to sandbox_id + task_id via compare_digest; zero secret leaks.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

from packages.config import get_settings

_FORMAT_VER = "sbx1"
_FALLBACK_SALT = "manus-sandbox-token-v1"


class SandboxTokenError(ValueError):
    """Raised when a sandbox token is missing, malformed, expired, or misbound."""


@dataclass(frozen=True, slots=True)
class SandboxTokenClaims:
    """Verified identity claims embedded in a per-sandbox bearer token."""

    sandbox_id: str
    task_id: str
    issued_at: int
    expires_at: int
    jti: str


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(encoded: str) -> bytes:
    pad = "=" * ((4 - (len(encoded) % 4)) % 4)
    try:
        return base64.urlsafe_b64decode(f"{encoded}{pad}".encode("ascii"))
    except Exception as exc:
        raise SandboxTokenError("Malformed sandbox token encoding") from exc


def _resolve_secret(secret: str | None) -> str:
    if secret is not None:
        cleaned = secret.strip()
        if not cleaned:
            raise SandboxTokenError("Sandbox token signing secret must not be empty")
        return cleaned
    cfg_secret = get_settings().sandbox.token_secret
    if cfg_secret is not None:
        val = cfg_secret.get_secret_value().strip()
        if val:
            return val
    raise SandboxTokenError("SANDBOX_TOKEN_SECRET is not configured")


def _sign_body(body_b64: str, secret: str) -> str:
    mac = hmac.new(
        secret.encode("utf-8"),
        f"{_FORMAT_VER}.{body_b64}".encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64url_encode(mac)


def derive_sandbox_secret(
    sandbox_id: str, task_id: str, *, master_secret: str | None = None
) -> str:
    """Derive a per-sandbox container secret without exposing master key material."""
    if not sandbox_id.strip() or not task_id.strip():
        raise SandboxTokenError("sandbox_id and task_id must be non-empty")
    master = _resolve_secret(master_secret)
    msg = f"{_FALLBACK_SALT}:{sandbox_id}:{task_id}".encode()
    return hmac.new(master.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def derive_sandbox_auth_secret(
    sandbox_id: str, *, master_secret: str | None = None
) -> str:
    """Derive one stable tool-server secret per sandbox (independent of task)."""
    return derive_sandbox_secret(sandbox_id, "toolserver", master_secret=master_secret)


def mint_sandbox_token(
    sandbox_id: str,
    task_id: str,
    *,
    secret: str | None = None,
    ttl_s: int = 3600,
    now_s: int | None = None,
) -> str:
    """Mint a time-bounded HMAC token strictly bound to (sandbox_id, task_id)."""
    sid = sandbox_id.strip()
    tid = task_id.strip()
    if not sid or not tid:
        raise SandboxTokenError("sandbox_id and task_id must not be empty")
    if ttl_s <= 0:
        raise SandboxTokenError("ttl_s must be positive")
    key = _resolve_secret(secret)
    issued = int(time.time()) if now_s is None else int(now_s)
    payload = {
        "v": 1,
        "sid": sid,
        "tid": tid,
        "iat": issued,
        "exp": issued + ttl_s,
        "jti": secrets.token_hex(8),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    body = _b64url_encode(raw)
    sig = _sign_body(body, key)
    return f"{_FORMAT_VER}.{body}.{sig}"


def verify_sandbox_token(
    token: str,
    *,
    sandbox_id: str,
    task_id: str | None = None,
    secret: str | None = None,
    now_s: int | None = None,
    clock_skew_s: int = 5,
) -> SandboxTokenClaims:
    """Verify token signature, expiry, and exact sandbox_id/task_id binding."""
    if not token or not sandbox_id.strip():
        raise SandboxTokenError("Sandbox token and sandbox_id are required")
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != _FORMAT_VER:
        raise SandboxTokenError("Invalid sandbox token format")
    key = _resolve_secret(secret)
    expected_sig = _sign_body(parts[1], key)
    if not hmac.compare_digest(parts[2], expected_sig):
        raise SandboxTokenError("Invalid sandbox token signature")

    try:
        data = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except SandboxTokenError:
        raise
    except Exception as exc:
        raise SandboxTokenError("Malformed sandbox token payload") from exc

    if not isinstance(data, dict) or data.get("v") != 1:
        raise SandboxTokenError("Unsupported sandbox token version")
    tok_sid = str(data.get("sid") or "")
    tok_tid = str(data.get("tid") or "")
    if not hmac.compare_digest(tok_sid, sandbox_id.strip()):
        raise SandboxTokenError("Sandbox token is not valid for this sandbox_id")
    if task_id is not None and not hmac.compare_digest(tok_tid, task_id.strip()):
        raise SandboxTokenError("Sandbox token is not valid for this task_id")

    iat = data.get("iat")
    exp = data.get("exp")
    if not isinstance(iat, int) or not isinstance(exp, int):
        raise SandboxTokenError("Sandbox token missing integer timestamps")
    current = int(time.time()) if now_s is None else int(now_s)
    if current > exp + max(0, clock_skew_s):
        raise SandboxTokenError("Sandbox token has expired")

    return SandboxTokenClaims(
        sandbox_id=tok_sid,
        task_id=tok_tid,
        issued_at=iat,
        expires_at=exp,
        jti=str(data.get("jti") or ""),
    )


def is_sandbox_token_valid(
    token: str,
    *,
    sandbox_id: str,
    task_id: str | None = None,
    secret: str | None = None,
    now_s: int | None = None,
) -> bool:
    """Return True if verify_sandbox_token succeeds, False otherwise."""
    try:
        verify_sandbox_token(
            token,
            sandbox_id=sandbox_id,
            task_id=task_id,
            secret=secret,
            now_s=now_s,
        )
    except SandboxTokenError:
        return False
    return True


class SandboxTokenManager:
    """Stateful helper minting and validating per-sandbox tokens safely."""

    def __init__(self, *, secret: str | None = None, default_ttl_s: int = 3600) -> None:
        if default_ttl_s <= 0:
            raise ValueError("default_ttl_s must be positive")
        self._secret = secret
        self.default_ttl_s = default_ttl_s

    def __repr__(self) -> str:
        return f"SandboxTokenManager(default_ttl_s={self.default_ttl_s}, secret='***')"

    def mint(
        self,
        sandbox_id: str,
        task_id: str,
        *,
        ttl_s: int | None = None,
        now_s: int | None = None,
    ) -> str:
        """Mint a token for (sandbox_id, task_id)."""
        return mint_sandbox_token(
            sandbox_id,
            task_id,
            secret=self._secret,
            ttl_s=self.default_ttl_s if ttl_s is None else ttl_s,
            now_s=now_s,
        )

    def verify(
        self,
        token: str,
        *,
        sandbox_id: str,
        task_id: str | None = None,
        now_s: int | None = None,
    ) -> SandboxTokenClaims:
        """Verify token signature, expiry, and binding."""
        return verify_sandbox_token(
            token,
            sandbox_id=sandbox_id,
            task_id=task_id,
            secret=self._secret,
            now_s=now_s,
        )


__all__ = [
    "SandboxTokenClaims",
    "SandboxTokenError",
    "SandboxTokenManager",
    "derive_sandbox_auth_secret",
    "derive_sandbox_secret",
    "is_sandbox_token_valid",
    "mint_sandbox_token",
    "verify_sandbox_token",
]
