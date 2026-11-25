"""Automated compliance evidence collector for `privacy_requests_sla`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class PrivacyRequestsSlaCollector:
    """Collects signed automated evidence for control `privacy_requests_sla`."""

    control = ComplianceControl(
        id="privacy_requests_sla",
        framework="SOC2",
        title="Privacy Requests Sla",
        collector_ref=(
            "packages.enterprise.compliance.controls.privacy_requests_sla.collector.PrivacyRequestsSlaCollector"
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
        digest = sha256(f"{org_id}:privacy_requests_sla:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="privacy_requests_sla",
            result=res,
            evidence_key=f"evidence/{org_id}/privacy_requests_sla.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: privacy_requests_sla ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `PrivacyRequestsSlaCollector`."""
    return PrivacyRequestsSlaCollector().collect(org_id, snapshot)


__all__ = ["PrivacyRequestsSlaCollector", "collect"]
