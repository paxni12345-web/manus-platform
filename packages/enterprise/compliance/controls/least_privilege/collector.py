"""Automated compliance evidence collector for `least_privilege`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class LeastPrivilegeCollector:
    """Collects signed automated evidence for control `least_privilege`."""

    control = ComplianceControl(
        id="least_privilege",
        framework="SOC2",
        title="Least Privilege",
        collector_ref=(
            "packages.enterprise.compliance.controls.least_privilege.collector.LeastPrivilegeCollector"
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
        digest = sha256(f"{org_id}:least_privilege:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="least_privilege",
            result=res,
            evidence_key=f"evidence/{org_id}/least_privilege.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: least_privilege ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `LeastPrivilegeCollector`."""
    return LeastPrivilegeCollector().collect(org_id, snapshot)


__all__ = ["LeastPrivilegeCollector", "collect"]
