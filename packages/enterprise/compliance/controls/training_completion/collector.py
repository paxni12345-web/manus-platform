"""Automated compliance evidence collector for `training_completion`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class TrainingCompletionCollector:
    """Collects signed automated evidence for control `training_completion`."""

    control = ComplianceControl(
        id="training_completion",
        framework="SOC2",
        title="Training Completion",
        collector_ref=(
            "packages.enterprise.compliance.controls.training_completion.collector.TrainingCompletionCollector"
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
        digest = sha256(f"{org_id}:training_completion:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="training_completion",
            result=res,
            evidence_key=f"evidence/{org_id}/training_completion.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: training_completion ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `TrainingCompletionCollector`."""
    return TrainingCompletionCollector().collect(org_id, snapshot)


__all__ = ["TrainingCompletionCollector", "collect"]
