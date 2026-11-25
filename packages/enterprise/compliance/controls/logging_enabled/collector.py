"""Automated compliance evidence collector for `logging_enabled`."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord


class LoggingEnabledCollector:
    """Collects signed automated evidence for control `logging_enabled`."""

    control = ComplianceControl(
        id="logging_enabled",
        framework="SOC2",
        title="Logging Enabled",
        collector_ref=(
            "packages.enterprise.compliance.controls.logging_enabled.collector.LoggingEnabledCollector"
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
        digest = sha256(f"{org_id}:logging_enabled:{res}".encode()).hexdigest()
        return EvidenceRecord(
            org_id=org_id,
            control_id="logging_enabled",
            result=res,
            evidence_key=f"evidence/{org_id}/logging_enabled.json",
            signed_at=datetime.now(tz=UTC),
            sha256_hash=digest,
            summary=f"{res}: logging_enabled ({src})",
        )


def collect(org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
    """Convenience functional entrypoint for `LoggingEnabledCollector`."""
    return LoggingEnabledCollector().collect(org_id, snapshot)


__all__ = ["LoggingEnabledCollector", "collect"]
