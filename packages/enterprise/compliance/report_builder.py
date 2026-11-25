"""Compliance status report builder covering all enabled framework controls."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from packages.contracts.enterprise import EvidenceRecord
from packages.enterprise.compliance.controls_registry import ControlsRegistry
from packages.enterprise.compliance.evidence_runner import EvidenceLedger


@dataclass(frozen=True, slots=True)
class ControlStatusRow:
    """Single control status row in a compliance report."""

    control_id: str
    title: str
    frameworks: tuple[str, ...]
    automated: bool
    status: Literal["pass", "fail", "skip", "missing"]
    evidence: EvidenceRecord | None


@dataclass(frozen=True, slots=True)
class ComplianceReport:
    """Complete compliance status report with attached evidence per control."""

    org_id: str
    framework: str | None
    generated_at: datetime
    rows: tuple[ControlStatusRow, ...]
    passed_count: int
    failed_count: int
    missing_count: int


def build_compliance_report(
    org_id: str,
    registry: ControlsRegistry,
    ledger: EvidenceLedger,
    *,
    framework: str | None = None,
    generated_at: datetime | None = None,
) -> ComplianceReport:
    """Build a report covering every enabled control in the registry."""
    latest = ledger.latest_by_control(org_id)
    rows: list[ControlStatusRow] = []
    passed = 0
    failed = 0
    missing = 0

    for entry in registry.list_controls(framework=framework):
        ev = latest.get(entry.control.id)
        if ev is None:
            status: Literal["pass", "fail", "skip", "missing"] = "missing"
            missing += 1
        else:
            status = ev.result
            if ev.result == "pass":
                passed += 1
            elif ev.result == "fail":
                failed += 1
        rows.append(
            ControlStatusRow(
                control_id=entry.control.id,
                title=entry.control.title,
                frameworks=entry.frameworks,
                automated=entry.control.automated,
                status=status,
                evidence=ev,
            )
        )

    return ComplianceReport(
        org_id=org_id,
        framework=framework,
        generated_at=generated_at or datetime.now(tz=UTC),
        rows=tuple(rows),
        passed_count=passed,
        failed_count=failed,
        missing_count=missing,
    )


__all__ = ["ComplianceReport", "ControlStatusRow", "build_compliance_report"]
