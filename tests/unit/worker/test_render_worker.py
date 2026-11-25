"""Unit tests for apps/worker/render_worker.py verifying idempotent retry."""

from __future__ import annotations

from typing import Any

import pytest

from apps.worker.render_worker import RenderWorker
from packages.contracts.realtime import RenderJob, RenderJobState


@pytest.mark.asyncio
async def test_render_worker_retry_does_not_duplicate_output() -> None:
    """Retrying after a transient failure succeeds without duplicate uploads."""
    attempts = 0
    uploads: list[tuple[str, int]] = []

    async def _render(_spec: dict[str, Any]) -> bytes:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("transient ffmpeg failure")
        return b"mp4-bytes"

    async def _upload(key: str, data: bytes) -> str:
        uploads.append((key, len(data)))
        return key

    worker = RenderWorker(render_fn=_render, upload_fn=_upload)
    job = RenderJob(job_id="rj_01", task_id="task_1", timeline_spec={"clips": [1]})

    failed = await worker.process_job(job)
    assert failed.state == RenderJobState.failed
    assert uploads == []

    completed = await worker.process_job(failed)
    assert completed.state == RenderJobState.completed
    assert completed.output_key == "renders/task_1/rj_01.mp4"
    assert len(uploads) == 1

    # Re-running already completed job does not re-upload
    replayed = await worker.process_job(completed)
    assert replayed.state == RenderJobState.completed
    assert len(uploads) == 1
