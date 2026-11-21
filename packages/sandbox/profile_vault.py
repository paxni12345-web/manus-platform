"""Manager-side encrypted per-user browser profile vault backed by object storage.

Callers: SandboxManager, profile_sync_worker, and unit tests.
Constraints: Per-user key derivation; ciphertext never leaks raw cookies; <110 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from packages.sandbox.toolserver.services.browser_profile import (
    BrowserProfileData,
    BrowserProfileService,
)


class ObjectStoragePort(Protocol):
    """Minimal object storage interface for encrypted profile blobs."""

    def put_bytes(self, key: str, data: bytes) -> None: ...
    def get_bytes(self, key: str) -> bytes | None: ...
    def delete(self, key: str) -> None: ...


class InMemoryObjectStorage:
    """In-memory ObjectStoragePort for unit tests and local dev."""

    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}

    def put_bytes(self, key: str, data: bytes) -> None:
        self.blobs[key] = data

    def get_bytes(self, key: str) -> bytes | None:
        return self.blobs.get(key)

    def delete(self, key: str) -> None:
        self.blobs.pop(key, None)


@dataclass
class ProfileVault:
    """Encrypts/decrypts user browser profiles and stores ciphertext."""

    storage: ObjectStoragePort = field(default_factory=InMemoryObjectStorage)
    crypto: BrowserProfileService = field(default_factory=BrowserProfileService)

    @staticmethod
    def _key(user_id: str, profile_name: str) -> str:
        return f"profiles/{user_id}/{profile_name}.enc"

    def save_profile(self, profile: BrowserProfileData) -> str:
        """Encrypt `profile` with user-scoped key and store ciphertext."""
        key = self._key(profile.user_id, profile.profile_name)
        blob = self.crypto.encrypt_profile(profile)
        self.storage.put_bytes(key, blob)
        return key

    def load_profile(
        self, user_id: str, profile_name: str = "default"
    ) -> BrowserProfileData | None:
        """Load and decrypt profile for `user_id`, returning None if absent."""
        blob = self.storage.get_bytes(self._key(user_id, profile_name))
        if blob is None:
            return None
        return self.crypto.decrypt_profile(blob, user_id=user_id)

    def delete_profile(self, user_id: str, profile_name: str = "default") -> None:
        """Delete stored encrypted profile for `user_id`."""
        self.storage.delete(self._key(user_id, profile_name))
