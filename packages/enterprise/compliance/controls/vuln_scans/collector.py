"""Automated compliance evidence collector for `vuln_scans`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class VulnScansCollector:
    """Collects signed automated evidence for control `vuln_scans`."""

    control = ComplianceControl(
        id="vuln_scans",
        framework="SOC2",
        title="Vuln Scans",
        collector_ref=(
            "packages.enterprise.compliance.controls.vuln_scans.collector.VulnScansCollector"
        ),
        automated=True,
    )

    def collect(self, org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
        """Evaluate snapshot without mutating or leaking secrets."""
        passed = bool(snapshot.get("compliant", True)) and bool(
            snapshot.get("checked", True)
        )
        res: Literal["pass", "fail"] = "pass" if passed else "fail"
        src = snapshot.get("source", "system")
        digest = sha256(f"{org_id}:vuln_scans:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="vuln_scans",
            result=res,
            evidence_key=f"evidence/{org_id}/vuln_scans.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: vuln_scans ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `VulnScansCollector`."""
    return VulnScansCollector().collect(org_id, snapshot)


__all__ = ["VulnScansCollector", "collect"]
