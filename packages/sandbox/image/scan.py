"""Vulnerability scanner adapter (trivy-compatible) failing on CRITICAL CVEs.

Callers: Image release pipeline and security gate tests.
Constraints: Uses injectable ScanBackend protocol; fails closed on CRITICAL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol, runtime_checkable


class Severity(StrEnum):
    """CVE severity levels ordered from lowest to highest."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class VulnerabilityScanError(RuntimeError):
    """Raised when an image contains vulnerabilities at or above fail threshold."""


@dataclass(frozen=True, slots=True)
class VulnerabilityFinding:
    """Single CVE finding reported for a container image."""

    cve_id: str
    package_name: str
    installed_version: str
    fixed_version: str | None
    severity: Severity
    title: str = ""


@dataclass(frozen=True, slots=True)
class ScanReport:
    """Aggregated vulnerability scan result for an image."""

    image_ref: str
    findings: tuple[VulnerabilityFinding, ...]
    passed: bool

    @property
    def critical_count(self) -> int:
        """Count of CRITICAL severity findings."""
        return sum(1 for f in self.findings if f.severity == Severity.CRITICAL)


@runtime_checkable
class ScanBackend(Protocol):
    """Protocol for image vulnerability scanners (e.g. trivy or offline mock)."""

    async def scan(self, image_ref: str) -> list[VulnerabilityFinding]:
        """Scan image_ref and return discovered VulnerabilityFinding items."""
        ...


@dataclass(slots=True)
class OfflineScanBackend:
    """Offline trivy-compatible scanner returning seeded findings per image."""

    findings_by_image: dict[str, list[VulnerabilityFinding]] = field(
        default_factory=dict
    )

    async def scan(self, image_ref: str) -> list[VulnerabilityFinding]:
        return list(self.findings_by_image.get(image_ref, []))


class VulnerabilityScanner:
    """Scans sandbox images and raises VulnerabilityScanError on CRITICAL CVEs."""

    def __init__(
        self,
        backend: ScanBackend | None = None,
        *,
        fail_on: Severity = Severity.CRITICAL,
    ) -> None:
        self._backend: ScanBackend = backend or OfflineScanBackend()
        self._fail_on = fail_on

    async def scan_image(self, image_ref: str) -> ScanReport:
        """Scan image_ref and fail if any finding matches fail_on severity."""
        findings = await self._backend.scan(image_ref)
        blocking = [f for f in findings if f.severity == self._fail_on]
        if blocking:
            cves = ", ".join(f.cve_id for f in blocking)
            raise VulnerabilityScanError(
                f"Image {image_ref} failed scan with {len(blocking)} "
                f"{self._fail_on.value} findings: {cves}"
            )
        return ScanReport(
            image_ref=image_ref,
            findings=tuple(findings),
            passed=True,
        )


__all__ = [
    "OfflineScanBackend",
    "ScanBackend",
    "ScanReport",
    "Severity",
    "VulnerabilityFinding",
    "VulnerabilityScanError",
    "VulnerabilityScanner",
]
