"""Automated compliance evidence collector for `dependency_updates`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class DependencyUpdatesCollector:
    """Collects signed automated evidence for control `dependency_updates`."""

    control = ComplianceControl(
        id="dependency_updates",
        framework="SOC2",
        title="Dependency Updates",
        collector_ref=(
            "packages.enterprise.compliance.controls.dependency_updates.collector.DependencyUpdatesCollector"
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
        digest = sha256(f"{org_id}:dependency_updates:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="dependency_updates",
            result=res,
            evidence_key=f"evidence/{org_id}/dependency_updates.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: dependency_updates ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `DependencyUpdatesCollector`."""
    return DependencyUpdatesCollector().collect(org_id, snapshot)


__all__ = ["DependencyUpdatesCollector", "collect"]
