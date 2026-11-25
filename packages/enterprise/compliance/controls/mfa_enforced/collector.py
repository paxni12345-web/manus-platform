"""Automated compliance evidence collector for `mfa_enforced`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class MfaEnforcedCollector:
    """Collects signed automated evidence for control `mfa_enforced`."""

    control = ComplianceControl(
        id="mfa_enforced",
        framework="SOC2",
        title="Mfa Enforced",
        collector_ref=(
            "packages.enterprise.compliance.controls.mfa_enforced.collector.MfaEnforcedCollector"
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
        digest = sha256(f"{org_id}:mfa_enforced:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="mfa_enforced",
            result=res,
            evidence_key=f"evidence/{org_id}/mfa_enforced.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: mfa_enforced ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `MfaEnforcedCollector`."""
    return MfaEnforcedCollector().collect(org_id, snapshot)


__all__ = ["MfaEnforcedCollector", "collect"]
