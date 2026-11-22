"""Short-lived task-bound HS256 tokens for sandbox-to-server LLM proxy calls.

Callers: Worker sandbox runtime, server LLM proxy middleware, and unit tests.
Constraints: Never embeds real provider keys; strictly enforces task binding and exp.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Callable, Sequence
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from packages.config.settings import Settings, get_settings
from packages.contracts.errors import ErrorCode
from packages.llm.errors import LLMError

DEFAULT_PROXY_TTL_SECONDS: Final[int] = 300
MAX_PROXY_TTL_SECONDS: Final[int] = 3600
_PROXY_CLAIM_TYP: Final[str] = "llm_proxy"
_ISSUER: Final[str] = "manus-llm-proxy"
_AUDIENCE: Final[str] = "llm-proxy"


class ProxyAuthError(LLMError):
    """Raised when an LLM proxy token is missing, malformed, expired, or misbound."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.AUTH_UNAUTHORIZED,
    ) -> None:
        super().__init__(
            message,
            code=code,
            provider="proxy",
            retryable=False,
            http_status=401,
            hint="Request a fresh short-lived task-scoped LLM proxy token.",
        )


class ProxyTokenClaims(BaseModel):
    """Verified short-lived identity and scope claims for a sandbox LLM proxy call."""

    model_config = ConfigDict(frozen=True)

    task_id: str = Field(min_length=1)
    sandbox_id: str | None = None
    user_id: str | None = None
    org_id: str | None = None
    byok: bool = False
    allowed_models: tuple[str, ...] = ()
    iat: int
    exp: int
    jti: str = Field(min_length=1)
    iss: str = _ISSUER
    aud: str = _AUDIENCE


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    if not segment or any(ch.isspace() for ch in segment):
        raise ValueError("Invalid base64url segment")
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def _coerce_key_bytes(value: str | SecretStr) -> bytes:
    raw = value.get_secret_value() if isinstance(value, SecretStr) else value
    if not raw or not raw.strip():
        raise ValueError("Proxy signing key must not be empty")
    return raw.encode("utf-8")


class LLMProxyAuth:
    """Issues and verifies short-lived HS256 task-bound tokens for the LLM proxy."""

    def __init__(
        self,
        signing_key: str | SecretStr,
        *,
        default_ttl_seconds: int = DEFAULT_PROXY_TTL_SECONDS,
        max_ttl_seconds: int = MAX_PROXY_TTL_SECONDS,
        leeway_seconds: int = 5,
        clock_fn: Callable[[], int] | None = None,
    ) -> None:
        if default_ttl_seconds <= 0 or max_ttl_seconds < default_ttl_seconds:
            raise ValueError("TTL bounds must satisfy 0 < default_ttl <= max_ttl")
        if leeway_seconds < 0:
            raise ValueError("leeway_seconds must be >= 0")
        self._key = _coerce_key_bytes(signing_key)
        self._default_ttl = default_ttl_seconds
        self._max_ttl = max_ttl_seconds
        self._leeway = leeway_seconds
        self._clock = clock_fn or (lambda: int(time.time()))

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> LLMProxyAuth:
        """Construct LLMProxyAuth using sandbox.token_secret or auth.jwt_secret."""
        cfg = settings or get_settings()
        cand = cfg.sandbox.token_secret or cfg.auth.jwt_secret
        if cand is None or not cand.get_secret_value().strip():
            raise ProxyAuthError("Proxy signing key is not configured in settings")
        return cls(cand)

    def issue_token(
        self,
        *,
        task_id: str,
        sandbox_id: str | None = None,
        user_id: str | None = None,
        allowed_models: Sequence[str] = (),
        ttl_seconds: int | None = None,
    ) -> str:
        """Issue a short-lived signed token bound strictly to task_id."""
        clean_task = task_id.strip()
        if not clean_task:
            raise ValueError("task_id must not be empty")
        ttl = self._default_ttl if ttl_seconds is None else int(ttl_seconds)
        if ttl <= 0 or ttl > self._max_ttl:
            raise ValueError(f"ttl_seconds must be in (0, {self._max_ttl}]")

        now = self._clock()
        header = {"alg": "HS256", "typ": "JWT"}
        payload: dict[str, Any] = {
            "typ": _PROXY_CLAIM_TYP,
            "iss": _ISSUER,
            "aud": _AUDIENCE,
            "sub": clean_task,
            "task_id": clean_task,
            "iat": now,
            "exp": now + ttl,
            "jti": secrets.token_urlsafe(12),
        }
        if sandbox_id:
            payload["sandbox_id"] = sandbox_id
        if user_id:
            payload["user_id"] = user_id
        if allowed_models:
            payload["allowed_models"] = list(allowed_models)

        head_b64 = _b64url_encode(
            json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        body_b64 = _b64url_encode(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        sig = hmac.new(
            self._key, f"{head_b64}.{body_b64}".encode("ascii"), hashlib.sha256
        ).digest()
        return f"{head_b64}.{body_b64}.{_b64url_encode(sig)}"

    def verify_token(
        self,
        token: str,
        *,
        expected_task_id: str | None = None,
        expected_sandbox_id: str | None = None,
        model: str | None = None,
    ) -> ProxyTokenClaims:
        """Verify token signature, expiry, task binding, and allowed models."""
        parts = token.strip().split(".")
        if len(parts) != 3 or any(not p for p in parts):
            raise ProxyAuthError("Malformed LLM proxy token")
        head_b64, body_b64, sig_b64 = parts
        try:
            header = json.loads(_b64url_decode(head_b64))
            payload = json.loads(_b64url_decode(body_b64))
            provided_sig = _b64url_decode(sig_b64)
        except (ValueError, json.JSONDecodeError) as exc:
            raise ProxyAuthError("Invalid LLM proxy token encoding") from exc

        if not isinstance(header, dict) or not isinstance(payload, dict):
            raise ProxyAuthError("Invalid LLM proxy token structure")
        if header.get("alg") != "HS256":
            raise ProxyAuthError("Rejected LLM proxy token signing algorithm")

        expected_sig = hmac.new(
            self._key, f"{head_b64}.{body_b64}".encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise ProxyAuthError("Invalid LLM proxy token signature")

        now = self._clock()
        exp, iat = payload.get("exp"), payload.get("iat")
        if not isinstance(exp, int) or not isinstance(iat, int):
            raise ProxyAuthError("LLM proxy token missing timestamps")
        if now > exp + self._leeway:
            raise ProxyAuthError(
                "LLM proxy token has expired", code=ErrorCode.AUTH_TOKEN_EXPIRED
            )
        if payload.get("typ") != _PROXY_CLAIM_TYP or payload.get("aud") != _AUDIENCE:
            raise ProxyAuthError("Unexpected LLM proxy token type or audience")

        task_id = payload.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise ProxyAuthError("LLM proxy token missing task_id binding")
        if expected_task_id is not None and not hmac.compare_digest(
            task_id, expected_task_id
        ):
            raise ProxyAuthError("LLM proxy token task_id mismatch")

        sbx_id = payload.get("sandbox_id")
        if expected_sandbox_id is not None and (
            not isinstance(sbx_id, str)
            or not hmac.compare_digest(sbx_id, expected_sandbox_id)
        ):
            raise ProxyAuthError("LLM proxy token sandbox_id mismatch")

        models_raw = payload.get("allowed_models") or ()
        allowed = tuple(str(m) for m in models_raw)
        if model is not None and allowed and model not in allowed:
            raise ProxyAuthError(f"Model {model!r} not permitted by proxy token")

        return ProxyTokenClaims(
            task_id=task_id,
            sandbox_id=sbx_id if isinstance(sbx_id, str) else None,
            user_id=payload.get("user_id")
            if isinstance(payload.get("user_id"), str)
            else None,
            allowed_models=allowed,
            iat=iat,
            exp=exp,
            jti=str(payload.get("jti") or ""),
        )


__all__ = [
    "DEFAULT_PROXY_TTL_SECONDS",
    "LLMProxyAuth",
    "MAX_PROXY_TTL_SECONDS",
    "ProxyAuthError",
    "ProxyTokenClaims",
]
