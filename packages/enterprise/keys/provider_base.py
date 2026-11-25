"""Base interface and shared offline AEAD implementation for BYOK key providers."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from pydantic import BaseModel, ConfigDict


class KeyProviderError(RuntimeError):
    """Base error for key management provider operations."""


class KeyRevokedError(KeyProviderError):
    """Raised when attempting to use a revoked (crypto-shredded) key."""


class KeyUnavailableError(KeyProviderError):
    """Raised when a key provider is unavailable; fail-closed, never bypass."""


class WrappedKey(BaseModel):
    """Encrypted data encryption key (DEK) envelope produced by a KeyProvider."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str
    key_ref: str
    version: int
    nonce: bytes
    ciphertext: bytes
    algorithm: str = "AES-256-GCM"


@dataclass
class _KeyState:
    versions: dict[int, bytes] = field(default_factory=dict)
    current_version: int = 1
    revoked: bool = False
    expires_at: datetime | None = None
    has_permission: bool = True


class KeyProvider(ABC):
    """Abstract interface for customer-managed encryption key (BYOK) providers."""

    provider_name: str

    @abstractmethod
    def wrap_key(self, key_ref: str, plaintext_dek: bytes) -> WrappedKey:
        """Encrypt a data encryption key using the referenced customer key."""

    @abstractmethod
    def unwrap_key(self, wrapped: WrappedKey) -> bytes:
        """Decrypt a wrapped data encryption key using its recorded key version."""

    @abstractmethod
    def rotate_key(self, key_ref: str) -> int:
        """Create a new active key version while retaining old versions for reads."""

    @abstractmethod
    def revoke_key(self, key_ref: str) -> None:
        """Irreversibly destroy all key versions (crypto-shred)."""

    @abstractmethod
    def is_healthy(self, key_ref: str) -> bool:
        """Return True if the provider and key_ref are reachable and usable."""


class OfflineAeadKeyProvider(KeyProvider):
    """Shared offline AES-256-GCM key provider for deterministic local & unit use."""

    def __init__(self, provider_name: str) -> None:
        self.provider_name = provider_name
        self._keys: dict[str, _KeyState] = {}
        self._available = True

    def set_available(self, available: bool) -> None:
        """Simulate provider outage or recovery for health and fail-closed tests."""
        self._available = available

    def set_permission(self, key_ref: str, allowed: bool) -> None:
        """Simulate IAM/permission grant or revocation on a key."""
        self._ensure_key(key_ref).has_permission = allowed

    def set_expiry(self, key_ref: str, expires_at: datetime | None) -> None:
        """Set an optional expiration timestamp on a key."""
        self._ensure_key(key_ref).expires_at = expires_at

    def get_expiry(self, key_ref: str) -> datetime | None:
        """Return configured expiration timestamp for a key, if any."""
        state = self._keys.get(key_ref)
        return state.expires_at if state is not None else None

    def current_version(self, key_ref: str) -> int:
        """Return the active version number for key_ref."""
        return self._ensure_key(key_ref).current_version

    def _ensure_key(self, key_ref: str) -> _KeyState:
        state = self._keys.get(key_ref)
        if state is None:
            state = _KeyState(versions={1: os.urandom(32)}, current_version=1)
            self._keys[key_ref] = state
        return state

    def _require_usable(
        self, key_ref: str, *, now: datetime | None = None
    ) -> _KeyState:
        if not self._available:
            raise KeyUnavailableError(
                f"Provider {self.provider_name} is unavailable for {key_ref}"
            )
        state = self._ensure_key(key_ref)
        if state.revoked:
            raise KeyRevokedError(f"Key {key_ref!r} has been revoked")
        if not state.has_permission:
            raise KeyUnavailableError(
                f"Missing permission for key {key_ref!r} on {self.provider_name}"
            )
        ts = now or datetime.now(UTC)
        if state.expires_at is not None and ts >= state.expires_at:
            raise KeyUnavailableError(f"Key {key_ref!r} is expired")
        return state

    def wrap_key(self, key_ref: str, plaintext_dek: bytes) -> WrappedKey:
        """Wrap plaintext_dek with the current active version of key_ref."""
        if not plaintext_dek:
            raise ValueError("plaintext_dek must not be empty")
        state = self._require_usable(key_ref)
        ver = state.current_version
        kek = state.versions[ver]
        nonce = os.urandom(12)
        aad = f"{self.provider_name}:{key_ref}:v{ver}".encode()
        ciphertext = AESGCM(kek).encrypt(nonce, plaintext_dek, aad)
        return WrappedKey(
            provider=self.provider_name,
            key_ref=key_ref,
            version=ver,
            nonce=nonce,
            ciphertext=ciphertext,
        )

    def unwrap_key(self, wrapped: WrappedKey) -> bytes:
        """Unwrap a WrappedKey using the version recorded in the envelope."""
        if wrapped.provider != self.provider_name:
            raise KeyProviderError(
                f"Provider mismatch: expected {self.provider_name}, "
                f"got {wrapped.provider}"
            )
        state = self._require_usable(wrapped.key_ref)
        kek = state.versions.get(wrapped.version)
        if kek is None:
            raise KeyRevokedError(
                f"Key version v{wrapped.version} for {wrapped.key_ref!r} unavailable"
            )
        aad = f"{self.provider_name}:{wrapped.key_ref}:v{wrapped.version}".encode()
        return AESGCM(kek).decrypt(wrapped.nonce, wrapped.ciphertext, aad)

    def rotate_key(self, key_ref: str) -> int:
        """Add a new active key version while keeping prior versions for decryption."""
        state = self._require_usable(key_ref)
        next_ver = state.current_version + 1
        state.versions[next_ver] = os.urandom(32)
        state.current_version = next_ver
        return next_ver

    def revoke_key(self, key_ref: str) -> None:
        """Destroy all key material for key_ref so wrapped DEKs become unreadable."""
        if not self._available:
            raise KeyUnavailableError(
                f"Provider {self.provider_name} is unavailable for revoke"
            )
        state = self._ensure_key(key_ref)
        state.versions.clear()
        state.revoked = True

    def is_healthy(self, key_ref: str, *, now: datetime | None = None) -> bool:
        """Return True iff provider is available, permitted, and key is active."""
        try:
            self._require_usable(key_ref, now=now)
            return True
        except KeyProviderError:
            return False
