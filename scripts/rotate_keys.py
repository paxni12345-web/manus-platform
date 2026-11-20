"""Rotate JWT signing keys with kid versioning and overlapping grace-period support.

Callers: Security ops CLI (`python -m scripts.rotate_keys`), Auth key management tests.
Constraints: Preserves old keys during grace period; masks raw key material by default.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

KeyStatus = Literal["active", "grace", "retired"]


class JwtVerifyError(ValueError):
    """Raised when a JWT fails signature, kid, or expiration validation."""


def _utc(ts: datetime | None = None) -> datetime:
    t = ts or datetime.now(UTC)
    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)


class SigningKeyEntry(BaseModel):
    """One versioned signing key entry tracked within a rotating keyring."""

    model_config = ConfigDict(frozen=True)
    kid: str = Field(min_length=1)
    secret_material: str = Field(min_length=16, repr=False)
    algorithm: str = "HS256"
    status: KeyStatus = "active"
    created_at: datetime
    expires_at: datetime | None = None

    def is_valid_for_verify(self, *, at: datetime | None = None) -> bool:
        """Return True if this key may verify JWT signatures at time `at`."""
        if self.status == "active":
            return True
        if self.status == "grace":
            return self.expires_at is None or _utc(self.expires_at) > _utc(at)
        return False


class KeyRing(BaseModel):
    """Ordered set of active, grace-period, and retired JWT signing keys."""

    model_config = ConfigDict(frozen=True)
    version: int = 1
    active_kid: str = Field(min_length=1)
    keys: tuple[SigningKeyEntry, ...] = Field(min_length=1)

    def active_key(self) -> SigningKeyEntry:
        """Return the current primary signing key matching active_kid."""
        for entry in self.keys:
            if entry.kid == self.active_kid and entry.status == "active":
                return entry
        raise KeyError(f"Active signing key {self.active_kid!r} missing")

    def verification_keys(self, *, at: datetime | None = None) -> list[SigningKeyEntry]:
        """Return active and unexpired grace keys eligible for verification."""
        return [k for k in self.keys if k.is_valid_for_verify(at=at)]

    def to_public_summary(self) -> dict[str, Any]:
        """Return non-secret key lifecycle metadata suitable for logs or JSON."""
        meta = [
            {
                "kid": k.kid,
                "algorithm": k.algorithm,
                "status": k.status,
                "created_at": k.created_at.isoformat(),
                "expires_at": k.expires_at.isoformat() if k.expires_at else None,
            }
            for k in self.keys
        ]
        return {"version": self.version, "active_kid": self.active_kid, "keys": meta}


def generate_kid(prefix: str = "jwt", *, now: datetime | None = None) -> str:
    """Generate a sortable unique key identifier with timestamp and random suffix."""
    return f"{prefix}-{_utc(now):%Y%m%dT%H%M%SZ}-{secrets.token_hex(4)}"


def generate_signing_secret(nbytes: int = 32) -> str:
    """Generate cryptographically strong URL-safe HMAC key material."""
    return secrets.token_urlsafe(max(24, nbytes))


def _step_entry(
    entry: SigningKeyEntry, ref_now: datetime, grace_s: int, prune: bool
) -> SigningKeyEntry | None:
    if entry.status == "active":
        st = "grace" if grace_s > 0 else "retired"
        exp = ref_now + timedelta(seconds=max(0, grace_s))
        return entry.model_copy(update={"status": st, "expires_at": exp})
    if entry.status == "grace":
        if entry.expires_at is None or _utc(entry.expires_at) > ref_now:
            return entry
        return None if prune else entry.model_copy(update={"status": "retired"})
    return None if prune else entry


def rotate_keyring(
    current: KeyRing | None,
    *,
    grace_seconds: int = 86400,
    algorithm: str = "HS256",
    now: datetime | None = None,
    new_kid: str | None = None,
    new_secret: str | None = None,
    prune_retired: bool = False,
) -> KeyRing:
    """Promote a new active signing key while keeping prior active keys in grace."""
    ref_now = _utc(now)
    kept = [
        r
        for e in (current.keys if current else ())
        if (r := _step_entry(e, ref_now, grace_seconds, prune_retired)) is not None
    ]
    fresh = SigningKeyEntry(
        kid=new_kid or generate_kid(now=ref_now),
        secret_material=new_secret or generate_signing_secret(),
        algorithm=algorithm,
        status="active",
        created_at=ref_now,
    )
    return KeyRing(version=1, active_kid=fresh.kid, keys=(fresh, *kept))


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64_json(obj: Mapping[str, Any]) -> str:
    return _b64(json.dumps(obj, separators=(",", ":"), sort_keys=True).encode("utf-8"))


def _unb64(seg: str) -> bytes:
    return base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4))


def _sig(secret_text: str, msg: bytes) -> bytes:
    return hmac.new(secret_text.encode("utf-8"), msg, hashlib.sha256).digest()


def sign_hs256_token(
    keyring: KeyRing,
    claims: Mapping[str, Any],
    *,
    ttl_seconds: int = 900,
    now: datetime | None = None,
) -> str:
    """Sign an RFC 7519 HS256 JWT using the keyring's active key and kid header."""
    iat, key = int(_utc(now).timestamp()), keyring.active_key()
    h = _b64_json({"alg": "HS256", "typ": "JWT", "kid": key.kid})
    p = _b64_json({"iat": iat, "exp": iat + max(1, ttl_seconds), **claims})
    return f"{h}.{p}.{_b64(_sig(key.secret_material, f'{h}.{p}'.encode('ascii')))}"


def verify_hs256_token(
    token: str,
    keyring: KeyRing,
    *,
    now: datetime | None = None,
    leeway_seconds: int = 30,
) -> dict[str, Any]:
    """Verify an HS256 JWT against active and unexpired grace-period keys."""
    parts = token.split(".")
    if len(parts) != 3:
        raise JwtVerifyError("Malformed JWT structure")
    h_s, p_s, s_s = parts
    try:
        h, p = json.loads(_unb64(h_s)), json.loads(_unb64(p_s))
        sig = _unb64(s_s)
    except Exception as exc:
        raise JwtVerifyError(f"Invalid JWT encoding: {exc}") from exc
    if not isinstance(h, dict) or h.get("alg") != "HS256" or not isinstance(p, dict):
        raise JwtVerifyError("Unsupported JWT header or payload")
    cands = keyring.verification_keys(at=now)
    if (kid := h.get("kid")) is not None:
        cands = [k for k in cands if k.kid == str(kid)]
    if not cands:
        raise JwtVerifyError(f"Signing key {kid!r} is retired or expired")
    msg = f"{h_s}.{p_s}".encode("ascii")
    if not any(hmac.compare_digest(_sig(k.secret_material, msg), sig) for k in cands):
        raise JwtVerifyError("JWT signature verification failed")
    ref_ts = int(_utc(now).timestamp())
    if "exp" in p and ref_ts - leeway_seconds > int(p["exp"]):
        raise JwtVerifyError("JWT has expired")
    if "nbf" in p and ref_ts + leeway_seconds < int(p["nbf"]):
        raise JwtVerifyError("JWT is not yet valid")
    return dict(p)


def load_keyring(path: Path) -> KeyRing | None:
    """Load an existing JSON KeyRing from disk, or return None if absent."""
    return (
        KeyRing.model_validate_json(path.read_text("utf-8")) if path.is_file() else None
    )


def save_keyring(keyring: KeyRing, path: Path) -> Path:
    """Persist KeyRing as 0600 JSON on disk without printing raw secrets."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(keyring.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if os.name == "posix":
        path.chmod(0o600)
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for rotating the JWT signing keyring."""
    p = argparse.ArgumentParser(description="Rotate JWT signing keys with grace.")
    p.add_argument("--keyring", type=Path, default=Path(".secrets/jwt_keyring.json"))
    p.add_argument("--grace-hours", type=float, default=24.0)
    p.add_argument("--prune-retired", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(list(argv) if argv is not None else None)
    try:
        gr = max(0, int(a.grace_hours * 3600))
        cur = load_keyring(a.keyring)
        rot = rotate_keyring(cur, grace_seconds=gr, prune_retired=a.prune_retired)
        save_keyring(rot, a.keyring)
    except Exception as exc:
        print(f"error: key rotation failed: {exc}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(rot.to_public_summary(), indent=2))
    else:
        grace_n = sum(1 for k in rot.keys if k.status == "grace")
        print(f"rotated -> {a.keyring} (kid={rot.active_kid}, grace={grace_n})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
