"""LINE LIFF bridge for opening web UI and verifying LIFF ID tokens server-side."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import urlencode


@dataclass(frozen=True, slots=True)
class LiffIdTokenClaims:
    """Verified server-side claims extracted from a LIFF ID token."""

    sub: str
    aud: str
    exp: int
    name: str = ""


def build_liff_url(
    liff_id: str, path: str = "/", *, params: dict[str, str] | None = None
) -> str:
    """Build a canonical https://liff.line.me/<liff_id> URL with optional query."""
    clean_path = path if path.startswith("/") else f"/{path}"
    base = f"https://liff.line.me/{liff_id.strip()}{clean_path}"
    if params:
        return f"{base}?{urlencode(params)}"
    return base


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def sign_liff_test_token(
    claims: dict[str, object],
    *,
    channel_secret: str,
) -> str:
    """Create an HS256-signed JWT for local/unit LIFF verification tests."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(json.dumps(claims).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(
        channel_secret.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def verify_liff_id_token(
    id_token: str,
    *,
    channel_id: str,
    channel_secret: str,
    now_ts: int | None = None,
) -> LiffIdTokenClaims:
    """Verify HS256 signature, audience (channel_id), and expiration server-side."""
    parts = id_token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid LIFF ID token format")
    header_b64, payload_b64, sig_b64 = parts

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        channel_secret.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    actual_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(actual_sig, expected_sig):
        raise ValueError("Invalid LIFF ID token signature")

    claims_data = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if claims_data.get("aud") != channel_id:
        raise ValueError("LIFF ID token audience mismatch")
    exp = int(claims_data.get("exp", 0))
    current = now_ts if now_ts is not None else int(time.time())
    if exp <= current:
        raise ValueError("LIFF ID token expired")

    sub = str(claims_data.get("sub", "")).strip()
    if not sub:
        raise ValueError("LIFF ID token missing sub")
    return LiffIdTokenClaims(
        sub=sub,
        aud=str(claims_data["aud"]),
        exp=exp,
        name=str(claims_data.get("name", "")),
    )


__all__ = [
    "LiffIdTokenClaims",
    "build_liff_url",
    "sign_liff_test_token",
    "verify_liff_id_token",
]
