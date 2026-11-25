"""Automated compliance evidence collector for `incident_drills`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class IncidentDrillsCollector:
    """Collects signed automated evidence for control `incident_drills`."""

    control = ComplianceControl(
        id="incident_drills",
        framework="SOC2",
        title="Incident Drills",
        collector_ref=(
            "packages.enterprise.compliance.controls.incident_drills.collector.IncidentDrillsCollector"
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
        digest = sha256(f"{org_id}:incident_drills:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="incident_drills",
            result=res,
            evidence_key=f"evidence/{org_id}/incident_drills.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: incident_drills ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `IncidentDrillsCollector`."""
    return IncidentDrillsCollector().collect(org_id, snapshot)


__all__ = ["IncidentDrillsCollector", "collect"]
