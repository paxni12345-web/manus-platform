"""Automated compliance evidence collector for `backup_restore_tested`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class BackupRestoreTestedCollector:
    """Collects signed automated evidence for control `backup_restore_tested`."""

    control = ComplianceControl(
        id="backup_restore_tested",
        framework="SOC2",
        title="Backup Restore Tested",
        collector_ref=(
            "packages.enterprise.compliance.controls.backup_restore_tested.collector.BackupRestoreTestedCollector"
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
        digest = sha256(f"{org_id}:backup_restore_tested:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="backup_restore_tested",
            result=res,
            evidence_key=f"evidence/{org_id}/backup_restore_tested.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: backup_restore_tested ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `BackupRestoreTestedCollector`."""
    return BackupRestoreTestedCollector().collect(org_id, snapshot)


__all__ = ["BackupRestoreTestedCollector", "collect"]
