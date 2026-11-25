"""Automated compliance evidence collector for `sso_enforced`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class SsoEnforcedCollector:
    """Collects signed automated evidence for control `sso_enforced`."""

    control = ComplianceControl(
        id="sso_enforced",
        framework="SOC2",
        title="Sso Enforced",
        collector_ref=(
            "packages.enterprise.compliance.controls.sso_enforced.collector.SsoEnforcedCollector"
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
        digest = sha256(f"{org_id}:sso_enforced:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="sso_enforced",
            result=res,
            evidence_key=f"evidence/{org_id}/sso_enforced.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: sso_enforced ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `SsoEnforcedCollector`."""
    return SsoEnforcedCollector().collect(org_id, snapshot)


__all__ = ["SsoEnforcedCollector", "collect"]
