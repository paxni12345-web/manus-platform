"""Network egress ledger recording domain, volume, cadence, and anomaly flags."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import utc_now


@dataclass(frozen=True, slots=True)
class EgressEvent:
    """Single outbound network transfer from a sandbox."""

    sandbox_id: str
    domain: str
    bytes_sent: int
    recorded_at: datetime = utc_now()


@dataclass(frozen=True, slots=True)
class EgressAnomaly:
    """Flagged anomalous network egress pattern."""

    sandbox_id: str
    domain: str
    reason: str
    total_bytes: int
    request_count: int


class EgressLedger:
    """Record sandbox network egress and flag volume, cadence, or domain anomalies."""

    def __init__(
        self,
        *,
        max_bytes_per_domain: int = 10 * 1024 * 1024,
        max_requests_per_domain: int = 100,
        blocked_domains: set[str] | None = None,
    ) -> None:
        self.max_bytes_per_domain = max_bytes_per_domain
        self.max_requests_per_domain = max_requests_per_domain
        self.blocked_domains = frozenset(blocked_domains or set())
        self._events: list[EgressEvent] = []

    def record(
        self,
        sandbox_id: str,
        domain: str,
        bytes_sent: int,
        *,
        now: datetime | None = None,
    ) -> EgressEvent:
        """Record an outbound network event."""
        event = EgressEvent(
            sandbox_id=sandbox_id,
            domain=domain.lower(),
            bytes_sent=bytes_sent,
            recorded_at=now or utc_now(),
        )
        self._events.append(event)
        return event

    def detect_anomalies(self, sandbox_id: str) -> list[EgressAnomaly]:
        """Analyze egress events for a sandbox and return flagged anomalies."""
        by_domain: dict[str, list[EgressEvent]] = {}
        for ev in self._events:
            if ev.sandbox_id == sandbox_id:
                by_domain.setdefault(ev.domain, []).append(ev)

        anomalies: list[EgressAnomaly] = []
        for domain, events in sorted(by_domain.items()):
            total_bytes = sum(e.bytes_sent for e in events)
            count = len(events)
            reasons: list[str] = []
            if domain in self.blocked_domains:
                reasons.append("blocked_domain")
            if total_bytes > self.max_bytes_per_domain:
                reasons.append("volume_exceeded")
            if count > self.max_requests_per_domain:
                reasons.append("cadence_spike")
            if reasons:
                anomalies.append(
                    EgressAnomaly(
                        sandbox_id=sandbox_id,
                        domain=domain,
                        reason=",".join(reasons),
                        total_bytes=total_bytes,
                        request_count=count,
                    )
                )
        return anomalies
