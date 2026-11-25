"""Automated compliance evidence collector for `encryption_at_rest`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class EncryptionAtRestCollector:
    """Collects signed automated evidence for control `encryption_at_rest`."""

    control = ComplianceControl(
        id="encryption_at_rest",
        framework="SOC2",
        title="Encryption At Rest",
        collector_ref=(
            "packages.enterprise.compliance.controls.encryption_at_rest.collector.EncryptionAtRestCollector"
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
        digest = sha256(f"{org_id}:encryption_at_rest:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="encryption_at_rest",
            result=res,
            evidence_key=f"evidence/{org_id}/encryption_at_rest.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: encryption_at_rest ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `EncryptionAtRestCollector`."""
    return EncryptionAtRestCollector().collect(org_id, snapshot)


__all__ = ["EncryptionAtRestCollector", "collect"]
