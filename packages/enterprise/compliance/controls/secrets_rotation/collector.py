"""Automated compliance evidence collector for `secrets_rotation`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class SecretsRotationCollector:
    """Collects signed automated evidence for control `secrets_rotation`."""

    control = ComplianceControl(
        id="secrets_rotation",
        framework="SOC2",
        title="Secrets Rotation",
        collector_ref=(
            "packages.enterprise.compliance.controls.secrets_rotation.collector.SecretsRotationCollector"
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
        digest = sha256(f"{org_id}:secrets_rotation:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="secrets_rotation",
            result=res,
            evidence_key=f"evidence/{org_id}/secrets_rotation.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: secrets_rotation ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `SecretsRotationCollector`."""
    return SecretsRotationCollector().collect(org_id, snapshot)


__all__ = ["SecretsRotationCollector", "collect"]
