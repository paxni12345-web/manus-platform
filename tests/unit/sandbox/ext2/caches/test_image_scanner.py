"""Tests for image vulnerability and license scanner."""

from __future__ import annotations

from packages.sandbox.ext2.caches.image_scanner import (
    FindingSeverity,
    ImageScanner,
    ScanFinding,
)


def test_critical_finding_causes_scan_failure() -> None:
    scanner = ImageScanner(
        advisories={
            "openssl-old": [
                ScanFinding(
                    package="openssl-old",
                    severity=FindingSeverity.critical,
                    advisory_id="CVE-2026-9999",
                )
            ],
            "warn-pkg": [
                ScanFinding(
                    package="warn-pkg",
                    severity=FindingSeverity.low,
                    advisory_id="CVE-2026-0002",
                )
            ],
        }
    )

    fail_report = scanner.scan("img:1", ["openssl-old", "warn-pkg"])
    assert fail_report.passed is False

    pass_report = scanner.scan("img:2", ["warn-pkg"])
    assert pass_report.passed is True
