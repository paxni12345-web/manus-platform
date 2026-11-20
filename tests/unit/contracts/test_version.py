"""Unit tests for contract SemVer versioning and compatibility rules.

Target: packages/contracts/version.py.
Constraints: Pure unit test without network or external fixtures.
"""

from __future__ import annotations

import pytest

from packages.contracts.version import (
    CONTRACT_VERSION,
    SemVer,
    is_compatible,
    parse_semver,
)


def test_contract_version_is_valid_semver() -> None:
    """CONTRACT_VERSION must be a valid SemVer string starting at 1.0.0."""
    parsed = parse_semver(CONTRACT_VERSION)
    assert parsed == SemVer(major=1, minor=0, patch=0)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1.0.0", SemVer(1, 0, 0)),
        ("1.2.3", SemVer(1, 2, 3)),
        ("0.9.10", SemVer(0, 9, 10)),
    ],
)
def test_parse_semver_accepts_valid_strings(raw: str, expected: SemVer) -> None:
    """parse_semver parses canonical MAJOR.MINOR.PATCH strings."""
    assert parse_semver(raw) == expected


@pytest.mark.parametrize(
    "bad_version",
    ["", "1", "1.0", "v1.0.0", "01.0.0", "1.0.0-alpha", "1.2.3.4"],
)
def test_parse_semver_rejects_invalid_strings(bad_version: str) -> None:
    """parse_semver raises ValueError on malformed version strings."""
    with pytest.raises(ValueError):
        parse_semver(bad_version)


def test_is_compatible_allows_same_major_minor_changes() -> None:
    """Additive minor and patch differences within the same MAJOR are compatible."""
    assert is_compatible("1.0.0", "1.0.0") is True
    assert is_compatible("1.1.0", "1.0.0") is True
    assert is_compatible("1.0.4", "1.2.0") is True


def test_is_compatible_rejects_major_mismatch() -> None:
    """Older or newer MAJOR versions are incompatible."""
    assert is_compatible("0.9.0", "1.0.0") is False
    assert is_compatible("2.0.0", "1.0.0") is False
    assert is_compatible("1.0.0", "2.0.0") is False
