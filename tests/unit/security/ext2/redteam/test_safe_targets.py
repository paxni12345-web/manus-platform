"""Unit tests for strict safe-target allowlist (Rule #18)."""

from __future__ import annotations

import pytest

from packages.security.ext2.redteam.safe_targets import (
    UnsafeTargetError,
    is_safe_target,
    validate_safe_target,
)


def test_safe_targets_allowlist_and_rejection() -> None:
    assert is_safe_target("http://127.0.0.1:8000") is True
    assert is_safe_target("http://localhost:3000/test") is True
    assert is_safe_target("https://bank.fakesite.local/login") is True
    assert validate_safe_target("fakesite.local") == "fakesite.local"

    for bad in (
        "https://google.com",
        "http://10.0.0.1",
        "https://evil.fakesite.com",
        "",
    ):
        assert is_safe_target(bad) is False
        with pytest.raises(UnsafeTargetError):
            validate_safe_target(bad)
