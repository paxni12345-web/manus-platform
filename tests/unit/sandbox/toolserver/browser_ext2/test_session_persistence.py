"""Unit tests for browser_ext2.session_persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.sandbox.toolserver.browser_ext2.session_persistence import (
    BrowserProfile,
    SessionDecryptionError,
    SessionStore,
)


def test_other_user_cannot_open_profile(tmp_path: Path) -> None:
    store = SessionStore(tmp_path, b"test-master-key-bytes-32-bytes!!")
    profile = BrowserProfile(
        user_id="alice",
        site="bank.local",
        cookies={"sid": "secret-cookie"},
        local_storage={"theme": "dark"},
    )
    saved_path = store.save(profile, ttl_seconds=600.0, now=1000.0)

    loaded = store.load("alice", "bank.local", now=1100.0)
    assert loaded is not None
    assert loaded.cookies == {"sid": "secret-cookie"}

    with pytest.raises(SessionDecryptionError):
        store.load("bob", "bank.local", now=1100.0, path=saved_path)


def test_expired_profile_returns_none(tmp_path: Path) -> None:
    store = SessionStore(tmp_path, b"test-master-key-bytes-32-bytes!!")
    store.save(
        BrowserProfile(user_id="alice", site="shop.local"),
        ttl_seconds=60.0,
        now=1000.0,
    )
    assert store.load("alice", "shop.local", now=1070.0) is None
