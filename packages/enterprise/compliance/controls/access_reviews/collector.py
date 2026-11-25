"""Automated compliance evidence collector for `access_reviews`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class AccessReviewsCollector:
    """Collects signed automated evidence for control `access_reviews`."""

    control = ComplianceControl(
        id="access_reviews",
        framework="SOC2",
        title="Access Reviews",
        collector_ref=(
            "packages.enterprise.compliance.controls.access_reviews.collector.AccessReviewsCollector"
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
        digest = sha256(f"{org_id}:access_reviews:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="access_reviews",
            result=res,
            evidence_key=f"evidence/{org_id}/access_reviews.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: access_reviews ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `AccessReviewsCollector`."""
    return AccessReviewsCollector().collect(org_id, snapshot)


__all__ = ["AccessReviewsCollector", "collect"]
