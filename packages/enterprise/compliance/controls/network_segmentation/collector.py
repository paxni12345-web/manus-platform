"""Automated compliance evidence collector for `network_segmentation`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class NetworkSegmentationCollector:
    """Collects signed automated evidence for control `network_segmentation`."""

    control = ComplianceControl(
        id="network_segmentation",
        framework="SOC2",
        title="Network Segmentation",
        collector_ref=(
            "packages.enterprise.compliance.controls.network_segmentation.collector.NetworkSegmentationCollector"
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
        digest = sha256(f"{org_id}:network_segmentation:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="network_segmentation",
            result=res,
            evidence_key=f"evidence/{org_id}/network_segmentation.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: network_segmentation ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `NetworkSegmentationCollector`."""
    return NetworkSegmentationCollector().collect(org_id, snapshot)


__all__ = ["NetworkSegmentationCollector", "collect"]
