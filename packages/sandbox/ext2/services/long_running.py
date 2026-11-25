"""Long-running background process manager with health checks and clean shutdown."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from packages.contracts.common import new_ulid, utc_now


@dataclass(slots=True)
class BackgroundProcess:
    """Tracked background daemon (dev server, test DB) inside a sandbox."""

    process_id: str
    task_id: str
    command: str
    port: int | None = None
    ttl_seconds: int = 1800
    started_at: datetime = field(default_factory=utc_now)
    healthy: bool = True
    running: bool = True


class LongRunningManager:
    """Manage background processes with TTL expiry and task-completion cleanup."""

    def __init__(self) -> None:
        self._processes: dict[str, BackgroundProcess] = {}

    def start(
        self,
        *,
        task_id: str,
        command: str,
        port: int | None = None,
        ttl_seconds: int = 1800,
        now: datetime | None = None,
    ) -> BackgroundProcess:
        """Register and start a long-running background process."""
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        proc = BackgroundProcess(
            process_id=new_ulid(),
            task_id=task_id,
            command=command,
            port=port,
            ttl_seconds=ttl_seconds,
            started_at=_utc(now),
        )
        self._processes[proc.process_id] = proc
        return proc

    def reap_expired(self, *, now: datetime | None = None) -> list[str]:
        """Stop processes whose TTL has elapsed."""
        current = _utc(now)
        stopped: list[str] = []
        for proc in self._processes.values():
            if not proc.running:
                continue
            if current - _utc(proc.started_at) >= timedelta(seconds=proc.ttl_seconds):
                proc.running = False
                stopped.append(proc.process_id)
        return stopped

    def shutdown_task(self, task_id: str) -> int:
        """Cleanly terminate all running processes for a completed task."""
        stopped = 0
        for proc in self._processes.values():
            if proc.task_id == task_id and proc.running:
                proc.running = False
                stopped += 1
        return stopped

    def active_for_task(self, task_id: str) -> list[BackgroundProcess]:
        """Return currently running processes for a task."""
        return [
            p for p in self._processes.values() if p.task_id == task_id and p.running
        ]


def _utc(value: datetime | None) -> datetime:
    dt = value or utc_now()
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
