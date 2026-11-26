"""SPDX license catalog and dependency compatibility checker."""

from __future__ import annotations

from dataclasses import dataclass

_PERMISSIVE: frozenset[str] = frozenset(
    {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0-1.0"}
)
_WEAK_COPYLEFT: frozenset[str] = frozenset({"MPL-2.0", "LGPL-3.0-or-later"})
_STRONG_COPYLEFT: frozenset[str] = frozenset(
    {"GPL-3.0-only", "AGPL-3.0-only", "AGPL-3.0"}
)
_COMMERCIAL: frozenset[str] = frozenset({"Commercial"})

_INCOMPATIBLE_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("Commercial", "GPL-3.0-only"),
        ("Commercial", "AGPL-3.0-only"),
        ("Commercial", "AGPL-3.0"),
        ("MIT", "AGPL-3.0-only"),
        ("Apache-2.0", "GPL-2.0-only"),
    }
)


@dataclass(frozen=True)
class LicenseCompatibilityResult:
    """Outcome of checking two or more SPDX licenses for compatibility."""

    compatible: bool
    warnings: tuple[str, ...]


def is_known_license(spdx: str) -> bool:
    """Return True if the SPDX identifier is recognized by the marketplace."""
    return spdx in (_PERMISSIVE | _WEAK_COPYLEFT | _STRONG_COPYLEFT | _COMMERCIAL)


def check_license_compatibility(
    primary_spdx: str, dependency_licenses: tuple[str, ...]
) -> LicenseCompatibilityResult:
    """Check whether primary_spdx can be combined with dependency_licenses."""
    warnings: list[str] = []
    if not is_known_license(primary_spdx):
        warnings.append(f"Unknown primary license: {primary_spdx}")
    for dep in dependency_licenses:
        if not is_known_license(dep):
            warnings.append(f"Unknown dependency license: {dep}")
            continue
        if (primary_spdx, dep) in _INCOMPATIBLE_PAIRS or (
            dep,
            primary_spdx,
        ) in _INCOMPATIBLE_PAIRS:
            warnings.append(
                f"Incompatible license combination: {primary_spdx} with {dep}"
            )
        elif primary_spdx in _COMMERCIAL and dep in _STRONG_COPYLEFT:
            warnings.append(
                f"Commercial listing cannot bundle strong copyleft dependency {dep}"
            )
    return LicenseCompatibilityResult(
        compatible=len(warnings) == 0,
        warnings=tuple(warnings),
    )
