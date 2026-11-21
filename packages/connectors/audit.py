"""Connector write/send audit logger (metadata only, never message content).

Callers: ConnectorService and ToolFactory execution wrappers.
Constraints: Records actor, account_id, connector_id, tool_name, target, bytes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import utc_now


@dataclass(frozen=True, slots=True)
class ConnectorAuditRecord:
    """Metadata-only audit record for write/send connector actions."""

    actor_id: str
    account_id: str
    connector_id: str
    tool_name: str
    target: str
    payload_bytes: int
    recorded_at: datetime


class ConnectorAuditLogger:
    """In-memory / sink-backed audit recorder for connector write/send actions."""

    def __init__(self) -> None:
        self._records: list[ConnectorAuditRecord] = []

    def record(
        self,
        *,
        actor_id: str,
        account_id: str,
        connector_id: str,
        tool_name: str,
        target: str,
        payload_bytes: int,
    ) -> ConnectorAuditRecord:
        """Append a metadata-only audit entry without storing payload content."""
        entry = ConnectorAuditRecord(
            actor_id=actor_id,
            account_id=account_id,
            connector_id=connector_id,
            tool_name=tool_name,
            target=target,
            payload_bytes=max(0, payload_bytes),
            recorded_at=utc_now(),
        )
        self._records.append(entry)
        return entry

    def list_records(self) -> list[ConnectorAuditRecord]:
        """Return recorded audit entries in chronological order."""
        return list(self._records)


__all__ = ["ConnectorAuditLogger", "ConnectorAuditRecord"]
