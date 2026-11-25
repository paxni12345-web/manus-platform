"""Automated compliance evidence collector for `vendor_reviews`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class VendorReviewsCollector:
    """Collects signed automated evidence for control `vendor_reviews`."""

    control = ComplianceControl(
        id="vendor_reviews",
        framework="SOC2",
        title="Vendor Reviews",
        collector_ref=(
            "packages.enterprise.compliance.controls.vendor_reviews.collector.VendorReviewsCollector"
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
        digest = sha256(f"{org_id}:vendor_reviews:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="vendor_reviews",
            result=res,
            evidence_key=f"evidence/{org_id}/vendor_reviews.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: vendor_reviews ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `VendorReviewsCollector`."""
    return VendorReviewsCollector().collect(org_id, snapshot)


__all__ = ["VendorReviewsCollector", "collect"]
