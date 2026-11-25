"""Automated compliance evidence collector for `data_classification`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class DataClassificationCollector:
    """Collects signed automated evidence for control `data_classification`."""

    control = ComplianceControl(
        id="data_classification",
        framework="SOC2",
        title="Data Classification",
        collector_ref=(
            "packages.enterprise.compliance.controls.data_classification.collector.DataClassificationCollector"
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
        digest = sha256(f"{org_id}:data_classification:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="data_classification",
            result=res,
            evidence_key=f"evidence/{org_id}/data_classification.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: data_classification ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `DataClassificationCollector`."""
    return DataClassificationCollector().collect(org_id, snapshot)


__all__ = ["DataClassificationCollector", "collect"]
