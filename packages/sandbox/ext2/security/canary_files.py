"""Canary honeytoken files and environment variables for exfiltration detection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import utc_now


@dataclass(frozen=True, slots=True)
class CanarySpec:
    """Honeytoken file or environment variable deployed inside a sandbox."""

    canary_id: str
    sandbox_id: str
    kind: str  # "file" or "env"
    target: str
    marker: str


@dataclass(frozen=True, slots=True)
class CanaryAlert:
    """Security alert emitted when a honeytoken file or env var is accessed."""

    canary_id: str
    sandbox_id: str
    target: str
    accessor: str
    triggered_at: datetime


class CanaryRegistry:
    """Deploy honeytokens and emit alerts upon any read or exfiltration match."""

    def __init__(self) -> None:
        self._canaries: dict[str, list[CanarySpec]] = {}
        self._alerts: list[CanaryAlert] = []

    def plant(self, spec: CanarySpec) -> None:
        """Register a canary file or env variable for a sandbox."""
        self._canaries.setdefault(spec.sandbox_id, []).append(spec)

    def inspect_read(
        self,
        sandbox_id: str,
        target: str,
        *,
        accessor: str = "unknown",
        now: datetime | None = None,
    ) -> CanaryAlert | None:
        """Check whether a read target matches a planted canary and emit alert."""
        for spec in self._canaries.get(sandbox_id, ()):
            if spec.target == target:
                alert = CanaryAlert(
                    canary_id=spec.canary_id,
                    sandbox_id=sandbox_id,
                    target=target,
                    accessor=accessor,
                    triggered_at=now or utc_now(),
                )
                self._alerts.append(alert)
                return alert
        return None

    def inspect_egress_payload(
        self,
        sandbox_id: str,
        payload: str,
        *,
        accessor: str = "egress",
        now: datetime | None = None,
    ) -> list[CanaryAlert]:
        """Detect if any canary marker appears in outbound payload text."""
        matched: list[CanaryAlert] = []
        for spec in self._canaries.get(sandbox_id, ()):
            if spec.marker in payload:
                alert = CanaryAlert(
                    canary_id=spec.canary_id,
                    sandbox_id=sandbox_id,
                    target=spec.target,
                    accessor=accessor,
                    triggered_at=now or utc_now(),
                )
                self._alerts.append(alert)
                matched.append(alert)
        return matched

    def alerts(self, sandbox_id: str | None = None) -> list[CanaryAlert]:
        """Return recorded canary alerts, optionally filtered by sandbox_id."""
        if sandbox_id is None:
            return list(self._alerts)
        return [a for a in self._alerts if a.sandbox_id == sandbox_id]
