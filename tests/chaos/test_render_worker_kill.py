"""Chaos test: abrupt render worker kill terminates process and supports retry."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import RenderJob, RenderJobState
from packages.realtime.video.render_queue import RenderQueue


class _FakeProcess:
    def __init__(self) -> None:
        self._alive = True
        self.terminated = False

    @property
    def alive(self) -> bool:
        return self._alive

    def terminate(self) -> None:
        self.terminated = True
        self._alive = False


@pytest.mark.chaos
def test_render_worker_kill_terminates_process_and_allows_requeue() -> None:
    """Cancelling a stalled/killed render job terminates process; new job completes."""
    queue = RenderQueue()
    job1 = queue.enqueue(
        RenderJob(
            job_id="render-1",
            task_id="task-render-1",
            timeline_spec={"width": 1280, "height": 720},
        )
    )
    proc1 = _FakeProcess()
    queue.start(job1.job_id, process=proc1)
    assert queue.update_progress(job1.job_id, 0.45) == 0.45

    cancelled = queue.cancel(job1.job_id)
    assert cancelled.state == RenderJobState.cancelled
    assert proc1.terminated is True
    assert proc1.alive is False

    job2 = queue.enqueue(
        RenderJob(
            job_id="render-2",
            task_id="task-render-1",
            timeline_spec={"width": 1280, "height": 720},
        )
    )
    queue.start(job2.job_id, process=_FakeProcess())
    done = queue.complete(job2.job_id, output_key="s3://renders/render-2.mp4")
    assert done.state == RenderJobState.completed
    assert queue.get_progress(job2.job_id) == 1.0
