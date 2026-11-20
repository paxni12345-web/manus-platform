"""API key generation, peppered HMAC-SHA256 hashing, and timing-safe checks.

Produces prefixed API keys whose plaintext secret is wrapped in `SecretStr` and
never embedded in storage hashes, compatible with `ApiKeyModel` column limits.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from packages.contracts.errors import AppError, ErrorCode

API_KEY_DEFAULT_TAG: Final[str] = "mnk"
API_KEY_HASH_SCHEME: Final[str] = "hmac-sha256"
MAX_PREFIX_LENGTH: Final[int] = 32
MAX_HASH_LENGTH: Final[int] = 128

_PREFIX_RE: Final[re.Pattern[str]] = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
_HEX_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$")


class GeneratedApiKey(BaseModel):
    """Newly minted API key containing database fields and masked plaintext."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    prefix: str = Field(
        max_length=MAX_PREFIX_LENGTH,
        description="Public non-secret lookup prefix stored in DB.",
    )
    key_hash: str = Field(
        max_length=MAX_HASH_LENGTH,
        description="Peppered HMAC-SHA256 digest stored in DB.",
    )
    raw_key: SecretStr = Field(
        description="One-time plaintext API key (masked in repr and serialization)."
    )


def _extract_pepper(pepper: str | SecretStr) -> bytes:
    """Validate and return UTF-8 pepper bytes."""
    raw = pepper.get_secret_value() if isinstance(pepper, SecretStr) else pepper
    if len(raw) < 16:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "API key pepper must be at least 16 characters.",
        )
    return raw.encode("utf-8")


def extract_api_key_prefix(raw_key: str) -> str:
    """Parse and validate the lookup prefix from a raw API key (`prefix.secret`)."""
    if not raw_key or "." not in raw_key:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Malformed API key format.")
    prefix, secret_part = raw_key.split(".", 1)
    if (
        not _PREFIX_RE.fullmatch(prefix)
        or len(secret_part) < 16
        or any(ch.isspace() for ch in raw_key)
    ):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Malformed API key format.")
    return prefix


def hash_api_key(raw_key: str, *, pepper: str | SecretStr) -> str:
    """Compute a peppered HMAC-SHA256 storage hash (`hmac-sha256$<hex>`)."""
    if not raw_key or not raw_key.strip():
        raise AppError(ErrorCode.VALIDATION_ERROR, "API key must not be empty.")
    pepper_bytes = _extract_pepper(pepper)
    digest = hmac.new(
        pepper_bytes,
        raw_key.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    hashed = f"{API_KEY_HASH_SCHEME}${digest}"
    if len(hashed) > MAX_HASH_LENGTH:
        raise AppError(ErrorCode.INTERNAL_ERROR, "Computed API key hash too long.")
    return hashed


def verify_api_key(
    raw_key: str,
    stored_hash: str,
    *,
    pepper: str | SecretStr,
) -> bool:
    """Verify `raw_key` against `stored_hash` using constant-time comparison."""
    if not raw_key or not stored_hash:
        return False
    pepper_bytes = _extract_pepper(pepper)
    expected_digest = hmac.new(
        pepper_bytes,
        raw_key.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    parts = stored_hash.split("$", 1)
    if len(parts) != 2 or parts[0] != API_KEY_HASH_SCHEME:
        # Constant-time dummy compare avoids fast-path timing oracle on scheme checks.
        hmac.compare_digest(expected_digest, "0" * 64)
        return False

    stored_digest = parts[1].lower()
    if not _HEX_RE.fullmatch(stored_digest):
        hmac.compare_digest(expected_digest, "0" * 64)
        return False

    return hmac.compare_digest(expected_digest, stored_digest)


def generate_api_key(
    *,
    pepper: str | SecretStr,
    tag: str = API_KEY_DEFAULT_TAG,
) -> GeneratedApiKey:
    """Mint a new API key (`<tag>_<hex>.<secret>`) and its DB-ready digest."""
    clean_tag = tag.strip().lower()
    if not clean_tag or not re.fullmatch(r"[a-z0-9]{2,12}", clean_tag):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "API key tag must be 2-12 lowercase alphanumeric characters.",
        )

    prefix = f"{clean_tag}_{secrets.token_hex(6)}"
    secret_part = secrets.token_urlsafe(32)
    plaintext = f"{prefix}.{secret_part}"
    key_hash = hash_api_key(plaintext, pepper=pepper)
    return GeneratedApiKey(
        prefix=prefix,
        key_hash=key_hash,
        raw_key=SecretStr(plaintext),
    )
