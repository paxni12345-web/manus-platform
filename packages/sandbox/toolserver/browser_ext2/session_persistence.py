"""Encrypted per-user, per-site browser session persistence with TTL expiry.

Callers: browser_ext2 site_memory, core session lifecycle.
Constraints: ADR-003 compliant (no packages.config.secrets / db).
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken


class SessionDecryptionError(Exception):
    """Raised when a session profile cannot be decrypted by the given user/site."""


@dataclass(frozen=True, slots=True)
class BrowserProfile:
    """Serializable browser state for a single (user_id, site) pair."""

    user_id: str
    site: str
    cookies: dict[str, str] = field(default_factory=dict)
    local_storage: dict[str, str] = field(default_factory=dict)
    created_at: float = 0.0
    expires_at: float = 0.0


def _derive_fernet_key(master_key: bytes, user_id: str, site: str) -> bytes:
    info = f"browser_ext2:{user_id}:{site}".encode()
    digest = hashlib.sha256(master_key + b"|" + info).digest()
    return base64.urlsafe_b64encode(digest)


class SessionStore:
    """Encrypted on-disk store for per-user, per-site browser profiles."""

    def __init__(self, root_dir: Path, master_key: bytes) -> None:
        self._root = root_dir
        self._master_key = master_key
        self._root.mkdir(parents=True, exist_ok=True)

    def _profile_path(self, user_id: str, site: str) -> Path:
        slug = hashlib.sha256(f"{user_id}|{site}".encode()).hexdigest()[:24]
        return self._root / f"{slug}.enc"

    def save(
        self,
        profile: BrowserProfile,
        *,
        ttl_seconds: float = 3600.0,
        now: float | None = None,
    ) -> Path:
        """Encrypt and persist a browser profile with explicit TTL."""
        ts = now if now is not None else time.time()
        payload: dict[str, Any] = {
            "user_id": profile.user_id,
            "site": profile.site,
            "cookies": dict(profile.cookies),
            "local_storage": dict(profile.local_storage),
            "created_at": profile.created_at or ts,
            "expires_at": ts + ttl_seconds,
        }
        key = _derive_fernet_key(self._master_key, profile.user_id, profile.site)
        token = Fernet(key).encrypt(json.dumps(payload).encode("utf-8"))
        path = self._profile_path(profile.user_id, profile.site)
        path.write_bytes(token)
        return path

    def load(
        self,
        user_id: str,
        site: str,
        *,
        now: float | None = None,
        path: Path | None = None,
    ) -> BrowserProfile | None:
        """Decrypt and return profile if valid and unexpired; raise on wrong user."""
        target = path or self._profile_path(user_id, site)
        if not target.exists():
            return None
        key = _derive_fernet_key(self._master_key, user_id, site)
        try:
            raw = Fernet(key).decrypt(target.read_bytes())
        except InvalidToken as exc:
            raise SessionDecryptionError(
                f"Cannot decrypt profile for user={user_id} site={site}"
            ) from exc

        data = json.loads(raw.decode("utf-8"))
        if data.get("user_id") != user_id or data.get("site") != site:
            raise SessionDecryptionError("Profile ownership mismatch")
        ts = now if now is not None else time.time()
        if float(data.get("expires_at", 0.0)) <= ts:
            target.unlink(missing_ok=True)
            return None
        return BrowserProfile(
            user_id=str(data["user_id"]),
            site=str(data["site"]),
            cookies=dict(data.get("cookies", {})),
            local_storage=dict(data.get("local_storage", {})),
            created_at=float(data.get("created_at", 0.0)),
            expires_at=float(data.get("expires_at", 0.0)),
        )
