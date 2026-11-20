"""Contract semantic versioning constants and compatibility checks.

Callers: API version negotiation middleware, CLI/web clients, and contracts barrel.
Constraints: Pure stdlib only; minor/patch additions must stay backward-compatible.
"""

from __future__ import annotations

import re
from typing import Final, NamedTuple

CONTRACT_VERSION: Final[str] = "1.0.0"

_SEMVER_RE: Final[re.Pattern[str]] = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$"
)


class SemVer(NamedTuple):
    """Parsed semantic version triple."""

    major: int
    minor: int
    patch: int


def parse_semver(version: str) -> SemVer:
    """Parse a strict MAJOR.MINOR.PATCH version string."""
    match = _SEMVER_RE.fullmatch(version.strip())
    if match is None:
        raise ValueError(f"Invalid semantic version: {version!r}")
    return SemVer(
        major=int(match.group(1)),
        minor=int(match.group(2)),
        patch=int(match.group(3)),
    )


def is_compatible(
    client_version: str,
    server_version: str = CONTRACT_VERSION,
) -> bool:
    """Return True iff client and server share the same MAJOR contract version."""
    client = parse_semver(client_version)
    server = parse_semver(server_version)
    return client.major == server.major


__all__ = ["CONTRACT_VERSION", "SemVer", "is_compatible", "parse_semver"]
