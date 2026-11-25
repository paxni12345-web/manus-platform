"""Automated compliance evidence collector for `availability_slo`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class AvailabilitySloCollector:
    """Collects signed automated evidence for control `availability_slo`."""

    control = ComplianceControl(
        id="availability_slo",
        framework="SOC2",
        title="Availability Slo",
        collector_ref=(
            "packages.enterprise.compliance.controls.availability_slo.collector.AvailabilitySloCollector"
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
        digest = sha256(f"{org_id}:availability_slo:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="availability_slo",
            result=res,
            evidence_key=f"evidence/{org_id}/availability_slo.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: availability_slo ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `AvailabilitySloCollector`."""
    return AvailabilitySloCollector().collect(org_id, snapshot)


__all__ = ["AvailabilitySloCollector", "collect"]
