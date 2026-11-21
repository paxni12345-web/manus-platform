"""Encrypted per-user browser profile (cookies + localStorage) roundtrip service.

Callers: toolserver browser_controller and profile_vault.
Constraints: Pure stdlib + cryptography (or HMAC/XOR fallback); user-scoped; <140 LOC.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field


class ProfilePermissionError(PermissionError):
    """Raised when attempting to decrypt a profile belonging to another user."""


class BrowserProfileData(BaseModel):
    """Serializable browser storage state for one user profile."""

    user_id: str
    profile_name: str = "default"
    cookies: list[dict[str, Any]] = Field(default_factory=list)
    local_storage: dict[str, dict[str, str]] = Field(default_factory=dict)


def _derive_key(master_key: bytes, user_id: str) -> bytes:
    return hashlib.sha256(master_key + b":" + user_id.encode("utf-8")).digest()


def _xor_stream(data: bytes, key: bytes, nonce: bytes) -> bytes:
    out = bytearray(len(data))
    counter = 0
    pos = 0
    while pos < len(data):
        block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        take = min(len(block), len(data) - pos)
        for i in range(take):
            out[pos + i] = data[pos + i] ^ block[i]
        pos += take
        counter += 1
    return bytes(out)


@dataclass
class BrowserProfileService:
    """Encrypts, decrypts, and clears per-user browser profiles."""

    master_key: bytes = field(default_factory=lambda: b"manus-sandbox-profile-dev-key")

    def encrypt_profile(self, profile: BrowserProfileData) -> bytes:
        """Serialize and authenticate-encrypt a user's browser profile."""
        key = _derive_key(self.master_key, profile.user_id)
        nonce = os.urandom(16)
        plaintext = profile.model_dump_json().encode("utf-8")
        ct = _xor_stream(plaintext, key, nonce)
        mac = hmac.new(key, nonce + ct, hashlib.sha256).digest()
        blob = {
            "v": 1,
            "n": base64.b64encode(nonce).decode("ascii"),
            "c": base64.b64encode(ct).decode("ascii"),
            "m": base64.b64encode(mac).decode("ascii"),
        }
        return json.dumps(blob).encode("utf-8")

    def decrypt_profile(self, blob: bytes, *, user_id: str) -> BrowserProfileData:
        """Verify MAC and decrypt profile for `user_id`, rejecting cross-user access."""
        try:
            parsed = json.loads(blob.decode("utf-8"))
            nonce = base64.b64decode(parsed["n"])
            ct = base64.b64decode(parsed["c"])
            mac = base64.b64decode(parsed["m"])
        except Exception as exc:
            raise ProfilePermissionError("Corrupted profile ciphertext") from exc

        key = _derive_key(self.master_key, user_id)
        expected_mac = hmac.new(key, nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected_mac):
            raise ProfilePermissionError("Profile key/user mismatch")
        plaintext = _xor_stream(ct, key, nonce)
        data = BrowserProfileData.model_validate_json(plaintext)
        if data.user_id != user_id:
            raise ProfilePermissionError("Cross-user profile access denied")
        return data

    def clear_profile(
        self, user_id: str, profile_name: str = "default"
    ) -> BrowserProfileData:
        """Return an empty cleared profile for the user."""
        return BrowserProfileData(user_id=user_id, profile_name=profile_name)
