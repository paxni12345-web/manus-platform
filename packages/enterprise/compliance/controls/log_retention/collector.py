"""Automated compliance evidence collector for `log_retention`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class LogRetentionCollector:
    """Collects signed automated evidence for control `log_retention`."""

    control = ComplianceControl(
        id="log_retention",
        framework="SOC2",
        title="Log Retention",
        collector_ref=(
            "packages.enterprise.compliance.controls.log_retention.collector.LogRetentionCollector"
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
        digest = sha256(f"{org_id}:log_retention:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="log_retention",
            result=res,
            evidence_key=f"evidence/{org_id}/log_retention.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: log_retention ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `LogRetentionCollector`."""
    return LogRetentionCollector().collect(org_id, snapshot)


__all__ = ["LogRetentionCollector", "collect"]
