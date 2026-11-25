"""Asynchronous video render queue with progress tracking and process cancellation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from packages.contracts.realtime import RenderJob, RenderJobState


class ProcessHandle(Protocol):
    """Minimal process handle supporting termination on cancellation."""

    def terminate(self) -> None:
        """Terminate the underlying render process."""
        ...

    @property
    def alive(self) -> bool:
        """Return True if the render process is still running."""
        ...


@dataclass(slots=True)
class _QueuedEntry:
    job: RenderJob
    progress: float = 0.0
    process: ProcessHandle | None = None


class RenderQueue:
    """Manages queued/running RenderJobs with progress and clean cancellation."""

    def __init__(self) -> None:
        self._entries: dict[str, _QueuedEntry] = {}

    def enqueue(self, job: RenderJob) -> RenderJob:
        """Add a RenderJob to the queue."""
        queued = job.model_copy(update={"state": RenderJobState.queued})
        self._entries[queued.job_id] = _QueuedEntry(job=queued, progress=0.0)
        return queued

    def start(self, job_id: str, process: ProcessHandle | None = None) -> RenderJob:
        """Transition a queued job to running and attach its process handle."""
        entry = self._entries[job_id]
        if entry.job.state != RenderJobState.queued:
            raise ValueError(f"Job {job_id} is not queued")
        entry.job = entry.job.model_copy(update={"state": RenderJobState.running})
        entry.process = process
        return entry.job

    def update_progress(self, job_id: str, progress: float) -> float:
        """Update render progress in [0.0, 1.0]."""
        entry = self._entries[job_id]
        entry.progress = max(0.0, min(1.0, progress))
        return entry.progress

    def complete(self, job_id: str, output_key: str) -> RenderJob:
        """Mark a running job as completed."""
        entry = self._entries[job_id]
        entry.progress = 1.0
        entry.job = entry.job.model_copy(
            update={"state": RenderJobState.completed, "output_key": output_key}
        )
        return entry.job

    def cancel(self, job_id: str) -> RenderJob:
        """Cancel a job and terminate any attached render process."""
        entry = self._entries[job_id]
        if entry.process is not None and entry.process.alive:
            entry.process.terminate()
        entry.job = entry.job.model_copy(update={"state": RenderJobState.cancelled})
        return entry.job

    def get_job(self, job_id: str) -> RenderJob | None:
        """Return the current RenderJob state."""
        entry = self._entries.get(job_id)
        return entry.job if entry else None

    def get_progress(self, job_id: str) -> float:
        """Return current progress in [0.0, 1.0]."""
        return self._entries[job_id].progress
