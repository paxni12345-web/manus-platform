"""SIEM delivery queue with backpressure, retry, and dead-letter queue (DLQ)."""

from __future__ import annotations

from collections import deque

from pydantic import BaseModel, ConfigDict

from packages.enterprise.siem.base import SiemDeliveryError, SiemExporter
from packages.enterprise.siem.formats import SiemEvent


class BackpressureError(RuntimeError):
    """Raised when the SIEM delivery queue is at capacity."""


class DeliveryStats(BaseModel):
    """Snapshot of SIEM delivery queue, sent count, and DLQ state."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    queued: int
    delivered: int
    dead_lettered: int


class SiemDeliveryQueue:
    """Bounded in-memory delivery queue preserving events across destination outages."""

    def __init__(
        self,
        *,
        max_queue_size: int = 1000,
        batch_size: int = 50,
        max_delivery_attempts: int = 3,
    ) -> None:
        self._max_queue_size = max_queue_size
        self._batch_size = batch_size
        self._max_delivery_attempts = max_delivery_attempts
        self._queue: deque[tuple[SiemEvent, int]] = deque()
        self._dlq: list[SiemEvent] = []
        self._delivered_count = 0

    def enqueue(self, event: SiemEvent) -> None:
        """Enqueue an event, raising BackpressureError if queue is full."""
        if len(self._queue) >= self._max_queue_size:
            raise BackpressureError(
                f"SIEM queue full (max_queue_size={self._max_queue_size})"
            )
        self._queue.append((event, 0))

    @property
    def dead_letter_queue(self) -> tuple[SiemEvent, ...]:
        """Return events moved to the dead-letter queue after max attempts."""
        return tuple(self._dlq)

    def stats(self) -> DeliveryStats:
        """Return current queue, delivered, and dead-letter counts."""
        return DeliveryStats(
            queued=len(self._queue),
            delivered=self._delivered_count,
            dead_lettered=len(self._dlq),
        )

    async def flush_once(self, exporter: SiemExporter) -> int:
        """Attempt to send one batch; requeue or dead-letter on failure."""
        if not self._queue:
            return 0
        batch_items: list[tuple[SiemEvent, int]] = []
        while self._queue and len(batch_items) < self._batch_size:
            batch_items.append(self._queue.popleft())
        events = [item[0] for item in batch_items]
        try:
            result = await exporter.send(events)
            self._delivered_count += result.accepted
            return result.accepted
        except SiemDeliveryError:
            for event, attempts in reversed(batch_items):
                next_attempts = attempts + 1
                if next_attempts >= self._max_delivery_attempts:
                    self._dlq.append(event)
                else:
                    self._queue.appendleft((event, next_attempts))
            return 0

    async def drain(self, exporter: SiemExporter) -> int:
        """Flush all currently queued events once per batch."""
        total = 0
        batches = (len(self._queue) + self._batch_size - 1) // self._batch_size
        for _ in range(batches):
            total += await self.flush_once(exporter)
        return total
