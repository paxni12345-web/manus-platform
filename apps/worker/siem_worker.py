"""Background worker shipping queued audit events to SIEM with retry and DLQ.

Callers: apps.worker.main and test_siem_worker.
Constraints: Retries transient SIEM errors and dead-letters after max_attempts.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.enterprise import SiemConfig

SenderFn = Callable[[SiemConfig, dict[str, Any]], Awaitable[None] | None]


@dataclass
class QueuedSiemEvent:
    """In-flight SIEM event with retry tracking."""

    event_id: str
    config: SiemConfig
    payload: dict[str, Any]
    attempts: int = 0
    last_error: str | None = None


@dataclass
class SiemWorker:
    """Delivers queued SIEM events with bounded retries and dead-letter queue."""

    sender: SenderFn
    max_attempts: int = 3
    queue: list[QueuedSiemEvent] = field(default_factory=list)
    dlq: list[QueuedSiemEvent] = field(default_factory=list)
    delivered: list[str] = field(default_factory=list)

    def enqueue(
        self, event_id: str, config: SiemConfig, payload: dict[str, Any]
    ) -> None:
        """Add an event to the pending SIEM delivery queue."""
        self.queue.append(
            QueuedSiemEvent(event_id=event_id, config=config, payload=payload)
        )

    def _redact_payload(
        self, payload: dict[str, Any], redact_fields: list[str]
    ) -> dict[str, Any]:
        return {
            k: ("[REDACTED]" if k in redact_fields else v) for k, v in payload.items()
        }

    async def process_once(self) -> int:
        """Process one pass of the queue; returns delivered event count."""
        pending = list(self.queue)
        self.queue.clear()
        ok_count = 0
        for item in pending:
            if not item.config.enabled:
                continue
            item.attempts += 1
            try:
                safe = self._redact_payload(item.payload, item.config.redact_fields)
                res = self.sender(item.config, safe)
                if res is not None and hasattr(res, "__await__"):
                    await res
                self.delivered.append(item.event_id)
                ok_count += 1
            except Exception as exc:  # noqa: BLE001 - retry then dead-letter
                item.last_error = str(exc)
                if item.attempts >= self.max_attempts:
                    self.dlq.append(item)
                else:
                    self.queue.append(item)
        return ok_count


__all__ = ["QueuedSiemEvent", "SenderFn", "SiemWorker"]
