"""Unit tests for packages/skills/versioning.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError
from packages.skills.versioning import (
    compare_versions,
    is_upgrade,
    resolve_pinned_version,
)


def test_semver_comparison_and_pinning() -> None:
    assert compare_versions("1.2.0", "1.10.0") == -1
    assert compare_versions("2.0.0", "1.9.9") == 1
    assert compare_versions("1.0.0", "v1.0.0") == 0
    assert is_upgrade("1.0.0", "1.0.1") is True
    assert resolve_pinned_version(["1.0.0", "1.2.0", "1.1.0"]) == "1.2.0"
    assert resolve_pinned_version(["1.0.0", "1.2.0"], pinned="1.0.0") == "1.0.0"

    with pytest.raises(AppError):
        resolve_pinned_version(["1.0.0"], pinned="9.9.9")
