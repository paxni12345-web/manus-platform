"""Metadata-only egress audit logger (destination + byte sizes, never payloads).

Callers: Egress proxy main handler and audit exporters.
Constraints: Strictly forbids logging headers, URLs paths/queries, or body bytes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class EgressAuditEvent:
    """Metadata-only egress audit record (no payload, headers, or query strings)."""

    sandbox_id: str
    task_id: str
    org_id: str
    destination_host: str
    destination_port: int
    protocol: str
    allowed: bool
    bytes_sent: int
    bytes_received: int
    reason: str
    recorded_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@runtime_checkable
class EgressAuditSink(Protocol):
    """Port for writing metadata-only egress audit events."""

    async def write(self, event: EgressAuditEvent) -> None:
        """Persist or emit an EgressAuditEvent."""
        ...


@dataclass(slots=True)
class InMemoryEgressAuditSink:
    """In-memory egress audit sink for unit tests and offline verification."""

    events: list[EgressAuditEvent] = field(default_factory=list)

    async def write(self, event: EgressAuditEvent) -> None:
        self.events.append(event)


class EgressAuditLogger:
    """Records destination host/port and byte counts for egress_audit."""

    def __init__(self, sink: EgressAuditSink | None = None) -> None:
        self._sink: EgressAuditSink = sink or InMemoryEgressAuditSink()

    async def log_connection(
        self,
        *,
        sandbox_id: str,
        task_id: str,
        org_id: str,
        destination_host: str,
        destination_port: int,
        protocol: str,
        allowed: bool,
        bytes_sent: int = 0,
        bytes_received: int = 0,
        reason: str = "",
    ) -> EgressAuditEvent:
        """Emit an audit event containing only destination metadata and sizes."""
        event = EgressAuditEvent(
            sandbox_id=sandbox_id,
            task_id=task_id,
            org_id=org_id,
            destination_host=destination_host.strip().lower(),
            destination_port=destination_port,
            protocol=protocol.upper(),
            allowed=allowed,
            bytes_sent=max(0, bytes_sent),
            bytes_received=max(0, bytes_received),
            reason=reason,
        )
        await self._sink.write(event)
        return event


__all__ = [
    "EgressAuditEvent",
    "EgressAuditLogger",
    "EgressAuditSink",
    "InMemoryEgressAuditSink",
]
