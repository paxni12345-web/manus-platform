"""SemVer parsing, comparison, upgrade/downgrade, and version pinning for skills.

Callers: packages/skills/registry.py, installer.py, and unit tests.
Constraints: Strict MAJOR.MINOR.PATCH comparison; <= 280 LOC.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.contracts.errors import AppError, ErrorCode

_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")


@dataclass(frozen=True, order=True, slots=True)
class SemVer:
    """Comparable Semantic Version value object."""

    major: int
    minor: int
    patch: int

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


def parse_semver(version_str: str) -> SemVer:
    """Parse a SemVer string or raise SKILL_INVALID_MANIFEST."""
    match = _SEMVER_RE.fullmatch(version_str.strip())
    if match is None:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Invalid semantic version: {version_str!r}",
        )
    return SemVer(int(match.group(1)), int(match.group(2)), int(match.group(3)))


def compare_versions(a: str, b: str) -> int:
    """Return -1 if a < b, 0 if a == b, 1 if a > b."""
    va, vb = parse_semver(a), parse_semver(b)
    if va < vb:
        return -1
    if va > vb:
        return 1
    return 0


def is_upgrade(current: str, candidate: str) -> bool:
    """Return True if candidate is strictly newer than current."""
    return compare_versions(candidate, current) > 0


def resolve_pinned_version(
    available: list[str],
    pinned: str | None = None,
) -> str:
    """Return pinned version if present or highest available SemVer."""
    if not available:
        raise AppError(ErrorCode.SKILL_INVALID_MANIFEST, "No versions available")
    if pinned is not None:
        if pinned not in available:
            raise AppError(
                ErrorCode.SKILL_INVALID_MANIFEST,
                f"Pinned version {pinned!r} not found",
            )
        return pinned
    return str(max(parse_semver(v) for v in available))


__all__ = [
    "SemVer",
    "compare_versions",
    "is_upgrade",
    "parse_semver",
    "resolve_pinned_version",
]
