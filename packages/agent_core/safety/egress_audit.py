"""Per-task outbound data egress audit log.

Callers: agent_core/tool_dispatcher.py, agent_core/safety/__init__.py.
Constraints: Records every outbound tool call (tool, destination, byte size, ts).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from packages.contracts.common import TaskId


@dataclass(frozen=True, slots=True)
class EgressRecord:
    """Single outbound data transfer audit entry."""

    task_id: TaskId
    tool_name: str
    destination: str
    bytes_sent: int
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


class EgressAuditLog:
    """In-memory per-task audit trail of outbound data transfers."""

    def __init__(self) -> None:
        self._records: list[EgressRecord] = []

    def record(
        self,
        *,
        task_id: TaskId,
        tool_name: str,
        destination: str,
        bytes_sent: int,
    ) -> EgressRecord:
        """Append an outbound transfer record."""
        entry = EgressRecord(
            task_id=task_id,
            tool_name=tool_name,
            destination=destination,
            bytes_sent=max(0, bytes_sent),
        )
        self._records.append(entry)
        return entry

    def for_task(self, task_id: TaskId) -> list[EgressRecord]:
        """Return all egress records belonging to task_id."""
        return [r for r in self._records if r.task_id == task_id]

    @property
    def total_bytes(self) -> int:
        """Return total outbound bytes recorded."""
        return sum(r.bytes_sent for r in self._records)
