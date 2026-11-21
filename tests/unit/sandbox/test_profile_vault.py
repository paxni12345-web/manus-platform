"""Unit tests for packages/sandbox/profile_vault.py."""

from __future__ import annotations

import pytest

from packages.sandbox.profile_vault import InMemoryObjectStorage, ProfileVault
from packages.sandbox.toolserver.services.browser_profile import (
    BrowserProfileData,
    ProfilePermissionError,
)


def test_profile_vault_encrypts_at_rest_and_isolates_users() -> None:
    """Stores ciphertext in object storage without leaking cookie values."""
    storage = InMemoryObjectStorage()
    vault = ProfileVault(storage=storage)
    prof = BrowserProfileData(
        user_id="u1",
        cookies=[{"name": "auth", "value": "top-secret-token"}],
    )
    key = vault.save_profile(prof)
    assert b"top-secret-token" not in storage.blobs[key]

    loaded = vault.load_profile("u1")
    assert loaded is not None and loaded.cookies[0]["value"] == "top-secret-token"

    with pytest.raises(ProfilePermissionError):
        vault.crypto.decrypt_profile(storage.blobs[key], user_id="u2")
