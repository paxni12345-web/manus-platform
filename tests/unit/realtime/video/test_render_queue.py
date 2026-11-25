"""Unit tests for RenderQueue cancellation."""

from __future__ import annotations

from packages.contracts.realtime import RenderJob, RenderJobState
from packages.realtime.video.render_queue import RenderQueue


class _FakeProcess:
    def __init__(self) -> None:
        self.alive = True
        self.terminated = False

    def terminate(self) -> None:
        self.terminated = True
        self.alive = False


def test_render_queue_cancel_terminates_process() -> None:
    queue = RenderQueue()
    job = queue.enqueue(RenderJob(task_id="task-1"))
    proc = _FakeProcess()
    queue.start(job.job_id, process=proc)
    queue.update_progress(job.job_id, 0.5)
    assert queue.get_progress(job.job_id) == 0.5

    cancelled = queue.cancel(job.job_id)
    assert cancelled.state == RenderJobState.cancelled
    assert proc.terminated is True
    assert proc.alive is False
