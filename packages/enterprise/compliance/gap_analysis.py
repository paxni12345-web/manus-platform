"""Compliance gap analysis identifying missing, failed, or stale control evidence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from packages.enterprise.compliance.controls_registry import ControlsRegistry
from packages.enterprise.compliance.evidence_runner import EvidenceLedger


@dataclass(frozen=True, slots=True)
class ControlGap:
    """Represents a compliance gap for a specific control."""

    control_id: str
    reason: Literal["missing_evidence", "stale_evidence", "failed_control"]
    detail: str


def analyze_gaps(
    org_id: str,
    registry: ControlsRegistry,
    ledger: EvidenceLedger,
    *,
    framework: str | None = None,
    now: datetime | None = None,
) -> list[ControlGap]:
    """Find controls with missing, failed, or stale evidence."""
    ref = now or datetime.now(tz=UTC)
    latest = ledger.latest_by_control(org_id)
    gaps: list[ControlGap] = []

    for entry in registry.list_controls(framework=framework):
        ctrl_id = entry.control.id
        ev = latest.get(ctrl_id)
        if ev is None:
            gaps.append(
                ControlGap(
                    control_id=ctrl_id,
                    reason="missing_evidence",
                    detail="No evidence collected for control.",
                )
            )
            continue
        if ev.result == "fail":
            gaps.append(
                ControlGap(
                    control_id=ctrl_id,
                    reason="failed_control",
                    detail=f"Latest evidence failed: {ev.summary}",
                )
            )
            continue
        max_age = timedelta(hours=entry.frequency_hours)
        if ref - ev.signed_at > max_age:
            gaps.append(
                ControlGap(
                    control_id=ctrl_id,
                    reason="stale_evidence",
                    detail=f"Evidence older than {entry.frequency_hours}h SLA.",
                )
            )
    return gaps


__all__ = ["ControlGap", "analyze_gaps"]
