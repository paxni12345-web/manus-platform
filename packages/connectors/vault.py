"""Envelope token encryption vault with key rotation and leak-safe repr.

Callers: ConnectorService, OAuth TokenRefresher, and DB token persistence.
Constraints: Ciphertext/keys never appear in __repr__ or __str__; supports rotation.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from typing import Any

from cryptography.fernet import Fernet


@dataclass(frozen=True, slots=True)
class EncryptedEnvelope:
    """Opaque envelope-encrypted credential payload."""

    ciphertext: bytes
    key_id: str
    nonce: bytes

    def __repr__(self) -> str:
        return (
            f"EncryptedEnvelope(key_id={self.key_id!r}, bytes={len(self.ciphertext)})"
        )


def _derive_fernet_key(secret: bytes) -> bytes:
    digest = hashlib.sha256(secret).digest()
    return base64.urlsafe_b64encode(digest)


class EnvelopeVault:
    """Symmetric envelope vault using per-record data keys wrapped by a master key."""

    def __init__(
        self,
        *,
        master_keys: dict[str, bytes],
        active_key_id: str,
    ) -> None:
        if active_key_id not in master_keys:
            raise ValueError(
                f"active_key_id {active_key_id!r} missing from master_keys"
            )
        self._keys = {
            kid: Fernet(_derive_fernet_key(secret))
            for kid, secret in master_keys.items()
        }
        self._active_key_id = active_key_id

    @property
    def active_key_id(self) -> str:
        """Return the key_id used for new encryptions."""
        return self._active_key_id

    def encrypt(self, payload: dict[str, Any]) -> EncryptedEnvelope:
        """Encrypt a JSON-serializable credential dict under the active master key."""
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        data_key = Fernet.generate_key()
        data_cipher = Fernet(data_key)
        encrypted_payload = data_cipher.encrypt(raw)
        wrapped_dek = self._keys[self._active_key_id].encrypt(data_key)
        envelope_bytes = json.dumps(
            {
                "dek": wrapped_dek.decode("ascii"),
                "data": encrypted_payload.decode("ascii"),
            }
        ).encode("utf-8")
        return EncryptedEnvelope(
            ciphertext=envelope_bytes,
            key_id=self._active_key_id,
            nonce=os.urandom(16),
        )

    def decrypt(self, envelope: EncryptedEnvelope) -> dict[str, Any]:
        """Decrypt an EncryptedEnvelope using its recorded key_id."""
        master = self._keys.get(envelope.key_id)
        if master is None:
            raise KeyError(f"Unknown vault key_id: {envelope.key_id!r}")
        parsed = json.loads(envelope.ciphertext.decode("utf-8"))
        data_key = master.decrypt(parsed["dek"].encode("ascii"))
        raw = Fernet(data_key).decrypt(parsed["data"].encode("ascii"))
        result: dict[str, Any] = json.loads(raw.decode("utf-8"))
        return result

    def rotate(self, envelope: EncryptedEnvelope) -> EncryptedEnvelope:
        """Re-encrypt an older envelope under the current active_key_id."""
        payload = self.decrypt(envelope)
        return self.encrypt(payload)

    def __repr__(self) -> str:
        return (
            f"EnvelopeVault(active_key_id={self._active_key_id!r}, "
            f"key_count={len(self._keys)})"
        )


__all__ = ["EncryptedEnvelope", "EnvelopeVault"]
