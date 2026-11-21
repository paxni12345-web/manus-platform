"""Unit tests for packages/sandbox/toolserver/services/browser_profile.py."""

from __future__ import annotations

import pytest

from packages.sandbox.toolserver.services.browser_profile import (
    BrowserProfileData,
    BrowserProfileService,
    ProfilePermissionError,
)


def test_browser_profile_encrypt_roundtrip_and_user_isolation() -> None:
    """Encrypts profile for user A, decrypts for A, and blocks user B."""
    svc = BrowserProfileService()
    prof = BrowserProfileData(
        user_id="user-a",
        cookies=[{"name": "sid", "value": "secret-cookie"}],
        local_storage={"https://app.test": {"theme": "dark"}},
    )
    blob = svc.encrypt_profile(prof)
    assert b"secret-cookie" not in blob

    restored = svc.decrypt_profile(blob, user_id="user-a")
    assert restored.cookies[0]["value"] == "secret-cookie"

    with pytest.raises(ProfilePermissionError):
        svc.decrypt_profile(blob, user_id="user-b")
