"""Unit tests for VulnerabilityScanner failing closed on CRITICAL CVEs."""

from __future__ import annotations

import pytest

from packages.sandbox.image.scan import (
    OfflineScanBackend,
    Severity,
    VulnerabilityFinding,
    VulnerabilityScanError,
    VulnerabilityScanner,
)


async def test_vulnerability_scanner_fails_on_critical_and_passes_on_low() -> None:
    backend = OfflineScanBackend(
        findings_by_image={
            "manus/bad:latest": [
                VulnerabilityFinding(
                    cve_id="CVE-2026-0001",
                    package_name="openssl",
                    installed_version="3.0.0",
                    fixed_version="3.0.1",
                    severity=Severity.CRITICAL,
                    title="Critical bug",
                )
            ],
            "manus/ok:latest": [
                VulnerabilityFinding(
                    cve_id="CVE-2026-0002",
                    package_name="curl",
                    installed_version="8.0.0",
                    fixed_version=None,
                    severity=Severity.LOW,
                )
            ],
        }
    )
    scanner = VulnerabilityScanner(backend=backend)

    ok_report = await scanner.scan_image("manus/ok:latest")
    assert ok_report.passed is True
    assert ok_report.critical_count == 0

    with pytest.raises(VulnerabilityScanError, match="CVE-2026-0001"):
        await scanner.scan_image("manus/bad:latest")
