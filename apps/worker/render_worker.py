"""Asynchronous video render worker with idempotent artifact upload.

Callers: apps.worker.main and worker unit tests.
Constraints: Retrying a failed job never duplicates output uploads; <= 300 LOC.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.realtime import RenderJob, RenderJobState

RenderFn = Callable[[dict[str, Any]], Awaitable[bytes]]
UploadFn = Callable[[str, bytes], Awaitable[str]]


@dataclass(slots=True)
class RenderWorker:
    """Executes video timeline render jobs and uploads outputs idempotently."""

    render_fn: RenderFn
    upload_fn: UploadFn
    _uploaded_keys: dict[str, str] = field(default_factory=dict)

    async def process_job(self, job: RenderJob) -> RenderJob:
        """Render timeline_spec and upload output once per job_id."""
        if job.state == RenderJobState.cancelled:
            return job

        if job.job_id in self._uploaded_keys:
            return job.model_copy(
                update={
                    "state": RenderJobState.completed,
                    "output_key": self._uploaded_keys[job.job_id],
                }
            )

        target_key = job.output_key or f"renders/{job.task_id}/{job.job_id}.mp4"
        try:
            payload = await self.render_fn(job.timeline_spec)
            uploaded_key = await self.upload_fn(target_key, payload)
        except Exception:
            return job.model_copy(update={"state": RenderJobState.failed})

        self._uploaded_keys[job.job_id] = uploaded_key
        return job.model_copy(
            update={
                "state": RenderJobState.completed,
                "output_key": uploaded_key,
            }
        )


__all__ = ["RenderFn", "RenderWorker", "UploadFn"]
