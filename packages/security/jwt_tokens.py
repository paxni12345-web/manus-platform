"""HS256 JWT issuer and verifier with kid key rotation and clock-skew tolerance.

Callers: API auth dependencies/routers and security barrel exports.
Constraints: Strictly pins alg='HS256' (rejects alg='none'), checks exp/nbf/typ.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Mapping
from typing import Any, Final, Literal

from pydantic import BaseModel, Field, SecretStr

from packages.contracts.errors import AppError, ErrorCode

TokenType = Literal["access", "refresh"]

DEFAULT_ACCESS_TTL_SECONDS: Final[int] = 900
DEFAULT_REFRESH_TTL_SECONDS: Final[int] = 2_592_000
DEFAULT_CLOCK_SKEW_SECONDS: Final[int] = 30


class JwtClaims(BaseModel):
    """Verified claims extracted from an access or refresh JWT."""

    sub: str = Field(min_length=1)
    typ: TokenType
    kid: str = Field(min_length=1)
    iat: int
    exp: int
    nbf: int | None = None
    jti: str = Field(min_length=1)
    extra: dict[str, Any] = Field(default_factory=dict)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    if not segment or any(ch.isspace() for ch in segment):
        raise ValueError("Invalid base64url segment")
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def _unwrap_key(key: str | SecretStr) -> bytes:
    raw = key.get_secret_value() if isinstance(key, SecretStr) else key
    if not raw or not raw.strip():
        raise ValueError("JWT signing key must not be empty")
    return raw.encode("utf-8")


def _auth_err(code: ErrorCode, message: str) -> AppError:
    return AppError(code, message, hint="Authenticate again to obtain a fresh token.")


class JwtTokenManager:
    """Stateless HS256 JWT manager supporting multi-key rotation by kid."""

    def __init__(
        self,
        *,
        active_kid: str = "v1",
        keys: Mapping[str, str | SecretStr] | None = None,
        secret: str | SecretStr | None = None,
        access_ttl_seconds: int = DEFAULT_ACCESS_TTL_SECONDS,
        refresh_ttl_seconds: int = DEFAULT_REFRESH_TTL_SECONDS,
        leeway_seconds: int = DEFAULT_CLOCK_SKEW_SECONDS,
    ) -> None:
        if keys:
            resolved = {kid: _unwrap_key(val) for kid, val in keys.items()}
        elif secret is not None:
            resolved = {active_kid: _unwrap_key(secret)}
        else:
            raise ValueError("Either keys mapping or secret must be provided")

        if active_kid not in resolved:
            raise ValueError(f"active_kid {active_kid!r} is missing from keys")
        if access_ttl_seconds <= 0 or refresh_ttl_seconds <= 0 or leeway_seconds < 0:
            raise ValueError("JWT TTLs must be > 0 and leeway >= 0")

        self._active_kid = active_kid
        self._keys = resolved
        self._access_ttl = access_ttl_seconds
        self._refresh_ttl = refresh_ttl_seconds
        self._leeway = leeway_seconds

    def _issue(
        self,
        subject: str,
        token_type: TokenType,
        ttl_seconds: int,
        *,
        extra_claims: Mapping[str, Any] | None = None,
        now: int | None = None,
    ) -> str:
        if not subject or not subject.strip():
            raise ValueError("JWT subject must not be empty")
        issued_at = int(time.time()) if now is None else now
        header = {"alg": "HS256", "typ": "JWT", "kid": self._active_kid}
        payload: dict[str, Any] = {
            "sub": subject,
            "typ": token_type,
            "iat": issued_at,
            "nbf": issued_at,
            "exp": issued_at + ttl_seconds,
            "jti": secrets.token_urlsafe(16),
        }
        if extra_claims:
            for k, v in extra_claims.items():
                if k not in {"sub", "typ", "iat", "nbf", "exp", "jti"}:
                    payload[k] = v

        head_b64 = _b64url_encode(
            json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        body_b64 = _b64url_encode(
            json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        signing_input = f"{head_b64}.{body_b64}".encode("ascii")
        sig = hmac.new(
            self._keys[self._active_kid], signing_input, hashlib.sha256
        ).digest()
        return f"{head_b64}.{body_b64}.{_b64url_encode(sig)}"

    def create_access_token(
        self,
        subject: str,
        *,
        ttl_seconds: int | None = None,
        extra_claims: Mapping[str, Any] | None = None,
        now: int | None = None,
    ) -> str:
        """Issue a short-lived signed access JWT for subject."""
        ttl = self._access_ttl if ttl_seconds is None else ttl_seconds
        return self._issue(subject, "access", ttl, extra_claims=extra_claims, now=now)

    def create_refresh_token(
        self,
        subject: str,
        *,
        ttl_seconds: int | None = None,
        extra_claims: Mapping[str, Any] | None = None,
        now: int | None = None,
    ) -> str:
        """Issue a long-lived signed refresh JWT for subject."""
        ttl = self._refresh_ttl if ttl_seconds is None else ttl_seconds
        return self._issue(subject, "refresh", ttl, extra_claims=extra_claims, now=now)

    def verify_token(
        self,
        token: str,
        *,
        expected_type: TokenType | None = None,
        now: int | None = None,
        leeway_seconds: int | None = None,
    ) -> JwtClaims:
        """Verify JWT algorithm, signature, kid, expiration, and token type."""
        parts = token.split(".")
        if len(parts) != 3 or any(not p for p in parts):
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "Malformed JWT structure")

        head_b64, body_b64, sig_b64 = parts
        try:
            header = json.loads(_b64url_decode(head_b64))
            payload = json.loads(_b64url_decode(body_b64))
            provided_sig = _b64url_decode(sig_b64)
        except (ValueError, json.JSONDecodeError) as exc:
            raise _auth_err(
                ErrorCode.AUTH_UNAUTHORIZED, "Invalid JWT encoding"
            ) from exc

        if not isinstance(header, dict) or not isinstance(payload, dict):
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "Invalid JWT header/payload")

        if header.get("alg") != "HS256":
            raise _auth_err(
                ErrorCode.AUTH_UNAUTHORIZED,
                "Unsupported or rejected JWT signing algorithm",
            )

        kid = header.get("kid")
        if not isinstance(kid, str) or kid not in self._keys:
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "Unknown JWT key identifier")

        signing_input = f"{head_b64}.{body_b64}".encode("ascii")
        expected_sig = hmac.new(self._keys[kid], signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "Invalid JWT signature")

        now_ts = int(time.time()) if now is None else now
        leeway = self._leeway if leeway_seconds is None else leeway_seconds
        exp = payload.get("exp")
        iat = payload.get("iat")
        nbf = payload.get("nbf")
        sub = payload.get("sub")
        typ = payload.get("typ")
        jti = payload.get("jti")

        if not isinstance(exp, int) or not isinstance(iat, int):
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "JWT missing numeric claims")
        if now_ts > exp + leeway:
            raise _auth_err(ErrorCode.AUTH_TOKEN_EXPIRED, "JWT has expired")
        if isinstance(nbf, int) and now_ts + leeway < nbf:
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "JWT is not valid yet")
        if not isinstance(sub, str) or not sub or typ not in {"access", "refresh"}:
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "JWT missing subject or type")
        if expected_type is not None and typ != expected_type:
            raise _auth_err(ErrorCode.AUTH_UNAUTHORIZED, "Unexpected JWT token type")

        extra = {
            k: v
            for k, v in payload.items()
            if k not in {"sub", "typ", "iat", "nbf", "exp", "jti"}
        }
        return JwtClaims(
            sub=sub,
            typ=typ,
            kid=kid,
            iat=iat,
            exp=exp,
            nbf=nbf if isinstance(nbf, int) else None,
            jti=str(jti) if jti else "missing",
            extra=extra,
        )


__all__ = [
    "DEFAULT_ACCESS_TTL_SECONDS",
    "DEFAULT_CLOCK_SKEW_SECONDS",
    "DEFAULT_REFRESH_TTL_SECONDS",
    "JwtClaims",
    "JwtTokenManager",
    "TokenType",
]
