"""Automated compliance evidence collector for `change_management`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class ChangeManagementCollector:
    """Collects signed automated evidence for control `change_management`."""

    control = ComplianceControl(
        id="change_management",
        framework="SOC2",
        title="Change Management",
        collector_ref=(
            "packages.enterprise.compliance.controls.change_management.collector.ChangeManagementCollector"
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
        digest = sha256(f"{org_id}:change_management:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="change_management",
            result=res,
            evidence_key=f"evidence/{org_id}/change_management.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: change_management ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `ChangeManagementCollector`."""
    return ChangeManagementCollector().collect(org_id, snapshot)


__all__ = ["ChangeManagementCollector", "collect"]
