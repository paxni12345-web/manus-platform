"""HMAC-SHA256 signed URL helpers with expiration and query-tampering protection.

Produces deterministic canonical signatures over URL path, host, query parameters,
and expiration timestamp, verified in constant time.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Final
from urllib.parse import SplitResult, parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from packages.contracts.errors import AppError, ErrorCode

SIGNATURE_PARAM: Final[str] = "sig"
EXPIRES_PARAM: Final[str] = "exp"


class SignedUrlVerification(BaseModel):
    """Decoded details returned after verifying an HMAC-signed URL."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    url: str = Field(description="Verified URL without signature parameter.")
    path: str = Field(description="Normalized URL path component.")
    expires_at: int = Field(ge=0, description="Unix timestamp when URL expires.")
    query_params: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Verified non-reserved query parameters.",
    )


def _extract_secret_bytes(secret: str | SecretStr) -> bytes:
    """Extract and validate non-empty UTF-8 signing key bytes."""
    raw = secret.get_secret_value() if isinstance(secret, SecretStr) else secret
    if not raw:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Signing secret must not be empty.",
        )
    return raw.encode("utf-8")


def _canonical_query(pairs: list[tuple[str, str]]) -> str:
    """Encode sorted query pairs deterministically for signing."""
    return urlencode(sorted(pairs), doseq=False)


def _signing_payload(parsed: SplitResult, pairs: list[tuple[str, str]]) -> bytes:
    """Build canonical byte payload covering scheme, authority, path, and query."""
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    query = _canonical_query(pairs)
    canonical = f"{scheme}\n{netloc}\n{path}\n{query}"
    return canonical.encode("utf-8")


def _compute_signature(key: bytes, payload: bytes) -> str:
    """Compute hex-encoded HMAC-SHA256 signature."""
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


def sign_url(
    url: str,
    *,
    secret: str | SecretStr,
    ttl_seconds: int = 300,
    now: int | None = None,
) -> str:
    """Return `url` signed with expiration (`exp`) and HMAC-SHA256 (`sig`)."""
    if not url or not url.strip():
        raise AppError(ErrorCode.VALIDATION_ERROR, "URL must not be empty.")
    if ttl_seconds <= 0:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Signed URL ttl_seconds must be positive.",
            details={"ttl_seconds": ttl_seconds},
        )

    key = _extract_secret_bytes(secret)
    parsed = urlsplit(url)
    if parsed.fragment:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Signed URLs must not contain URL fragments.",
        )

    current_ts = int(time.time()) if now is None else now
    expires_at = current_ts + ttl_seconds

    base_pairs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k not in {SIGNATURE_PARAM, EXPIRES_PARAM}
    ]
    signed_pairs = [*base_pairs, (EXPIRES_PARAM, str(expires_at))]
    sig = _compute_signature(key, _signing_payload(parsed, signed_pairs))
    final_query = urlencode([*signed_pairs, (SIGNATURE_PARAM, sig)], doseq=False)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, final_query, ""))


def validate_signed_url(
    url: str,
    *,
    secret: str | SecretStr,
    now: int | None = None,
) -> SignedUrlVerification:
    """Verify HMAC signature and expiry of `url`, raising `AppError` on failure."""
    if not url or not url.strip():
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Signed URL is empty.")

    key = _extract_secret_bytes(secret)
    parsed = urlsplit(url)
    if parsed.fragment:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            "Signed URL must not include a fragment.",
        )

    raw_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    sigs = [v for k, v in raw_pairs if k == SIGNATURE_PARAM]
    exps = [v for k, v in raw_pairs if k == EXPIRES_PARAM]
    if len(sigs) != 1 or len(exps) != 1:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            "Signed URL is missing required signature parameters.",
        )

    sig_value = sigs[0]
    exp_raw = exps[0]
    if not exp_raw.isdigit():
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            "Signed URL expiration timestamp is invalid.",
        )
    expires_at = int(exp_raw)

    base_pairs = [
        (k, v) for k, v in raw_pairs if k not in {SIGNATURE_PARAM, EXPIRES_PARAM}
    ]
    signed_pairs = [*base_pairs, (EXPIRES_PARAM, exp_raw)]
    expected_sig = _compute_signature(key, _signing_payload(parsed, signed_pairs))
    if not hmac.compare_digest(sig_value.lower(), expected_sig):
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            "Signed URL signature verification failed.",
        )

    current_ts = int(time.time()) if now is None else now
    if current_ts > expires_at:
        raise AppError(
            ErrorCode.AUTH_TOKEN_EXPIRED,
            "Signed URL has expired.",
            details={"expires_at": expires_at, "now": current_ts},
        )

    grouped: dict[str, list[str]] = {}
    for k, v in base_pairs:
        grouped.setdefault(k, []).append(v)

    clean_query = urlencode(base_pairs, doseq=False)
    clean_url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, clean_query, ""))
    return SignedUrlVerification(
        url=clean_url,
        path=parsed.path or "/",
        expires_at=expires_at,
        query_params=grouped,
    )


def verify_signed_url(
    url: str,
    *,
    secret: str | SecretStr,
    now: int | None = None,
) -> bool:
    """Return True if `url` has a valid signature and is not expired."""
    try:
        validate_signed_url(url, secret=secret, now=now)
    except AppError:
        return False
    return True
