"""Dynamic Trust Center snapshot and report generator backed by live system state."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.enterprise.trust_center.subprocessors import (
    Subprocessor,
    SubprocessorRegistry,
)


class LiveControlStatus(BaseModel):
    """Live posture of a single security or compliance control."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    control_id: str
    name: str
    status: Literal["passing", "degraded", "failing"]
    last_checked_at: datetime


class TrustCenterSnapshot(BaseModel):
    """Live-generated Trust Center state for an organization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    generated_at: datetime
    overall_status: Literal["operational", "degraded", "incident"]
    residency_region: str
    byok_enabled: bool
    siem_enabled: bool
    controls: tuple[LiveControlStatus, ...] = ()
    subprocessors: tuple[Subprocessor, ...] = ()
    policies: dict[str, bool] = Field(default_factory=dict)


class TrustCenterGenerator:
    """Builds Trust Center snapshots directly from live control and registry state."""

    def __init__(self, subprocessor_registry: SubprocessorRegistry) -> None:
        self._subprocessors = subprocessor_registry

    def generate(
        self,
        *,
        org_id: str,
        residency_region: str,
        byok_enabled: bool,
        siem_enabled: bool,
        controls: list[LiveControlStatus],
        policies: dict[str, bool],
        now: datetime | None = None,
    ) -> TrustCenterSnapshot:
        """Assemble a live TrustCenterSnapshot from current system telemetry."""
        ts = now or datetime.now(UTC)
        statuses = {c.status for c in controls}
        if "failing" in statuses:
            overall: Literal["operational", "degraded", "incident"] = "incident"
        elif "degraded" in statuses:
            overall = "degraded"
        else:
            overall = "operational"

        return TrustCenterSnapshot(
            org_id=org_id,
            generated_at=ts,
            overall_status=overall,
            residency_region=residency_region,
            byok_enabled=byok_enabled,
            siem_enabled=siem_enabled,
            controls=tuple(controls),
            subprocessors=self._subprocessors.list_active(),
            policies=dict(policies),
        )

    def render_markdown(self, snapshot: TrustCenterSnapshot) -> str:
        """Render a TrustCenterSnapshot as a Markdown status page."""
        lines = [
            f"# Trust Center ({snapshot.org_id})",
            f"- Overall Status: {snapshot.overall_status}",
            f"- Residency Region: {snapshot.residency_region}",
            f"- BYOK Enabled: {snapshot.byok_enabled}",
            f"- SIEM Enabled: {snapshot.siem_enabled}",
            "",
            "## Controls",
        ]
        for ctrl in snapshot.controls:
            lines.append(f"- {ctrl.control_id} ({ctrl.name}): {ctrl.status}")
        lines.extend(["", "## Subprocessors"])
        for sp in snapshot.subprocessors:
            lines.append(f"- {sp.name} ({sp.region}): {sp.purpose}")
        return "\n".join(lines)
