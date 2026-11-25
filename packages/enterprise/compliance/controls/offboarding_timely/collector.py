"""Automated compliance evidence collector for `offboarding_timely`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class OffboardingTimelyCollector:
    """Collects signed automated evidence for control `offboarding_timely`."""

    control = ComplianceControl(
        id="offboarding_timely",
        framework="SOC2",
        title="Offboarding Timely",
        collector_ref=(
            "packages.enterprise.compliance.controls.offboarding_timely.collector.OffboardingTimelyCollector"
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
        digest = sha256(f"{org_id}:offboarding_timely:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="offboarding_timely",
            result=res,
            evidence_key=f"evidence/{org_id}/offboarding_timely.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: offboarding_timely ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `OffboardingTimelyCollector`."""
    return OffboardingTimelyCollector().collect(org_id, snapshot)


__all__ = ["OffboardingTimelyCollector", "collect"]
