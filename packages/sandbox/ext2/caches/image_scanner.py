"""Vulnerability and license scanner for sandbox container images."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class FindingSeverity(StrEnum):
    """Vulnerability or license policy severity level."""

    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


@dataclass(frozen=True, slots=True)
class ScanFinding:
    """Single vulnerability or license finding on a package in an image."""

    package: str
    severity: FindingSeverity
    advisory_id: str
    license_id: str | None = None
    description: str = ""


@dataclass(frozen=True, slots=True)
class ScanReport:
    """Aggregated image scan result; fails if any CRITICAL finding is present."""

    image_tag: str
    findings: tuple[ScanFinding, ...]
    passed: bool


class ImageScanner:
    """Scan image packages against known advisories and denied licenses."""

    def __init__(
        self,
        advisories: dict[str, list[ScanFinding]] | None = None,
        package_licenses: dict[str, str] | None = None,
    ) -> None:
        self._advisories: dict[str, list[ScanFinding]] = {
            k.lower(): list(v) for k, v in (advisories or {}).items()
        }
        self._licenses: dict[str, str] = {
            k.lower(): v for k, v in (package_licenses or {}).items()
        }

    def scan(
        self,
        image_tag: str,
        packages: tuple[str, ...] | list[str],
        *,
        denied_licenses: frozenset[str] = frozenset(),
    ) -> ScanReport:
        """Scan all packages in an image and fail if any CRITICAL finding exists."""
        findings: list[ScanFinding] = []
        for pkg in packages:
            norm = pkg.lower()
            findings.extend(self._advisories.get(norm, ()))
            lic = self._licenses.get(norm)
            if lic is not None and lic in denied_licenses:
                findings.append(
                    ScanFinding(
                        package=norm,
                        severity=FindingSeverity.critical,
                        advisory_id=f"LICENSE-{lic}",
                        license_id=lic,
                        description=f"Denied license {lic}",
                    )
                )

        has_critical = any(f.severity is FindingSeverity.critical for f in findings)
        return ScanReport(
            image_tag=image_tag,
            findings=tuple(findings),
            passed=not has_critical,
        )
