"""Integration test: timeline -> FFmpeg argv -> render queue -> output -> credits."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from packages.agent_core.integration.billing_flow import BillingFlow
from packages.contracts.billing import LedgerEntry, LedgerKind, net_ledger_delta
from packages.contracts.realtime import RenderJob, RenderJobState
from packages.contracts.task import TaskStatus
from packages.realtime.video.ffmpeg_graph import FfmpegGraphBuilder
from packages.realtime.video.render_queue import RenderQueue
from packages.realtime.video.timeline_spec import (
    TimelineClip,
    TimelineOverlay,
    TimelineSpec,
)


class _InMemoryCreditStore:
    def __init__(self, initial: Decimal) -> None:
        self.entries: list[LedgerEntry] = [
            LedgerEntry(
                owner="org-1", kind=LedgerKind.grant, amount=initial, ref="seed"
            )
        ]
        self._holds: dict[str, tuple[str, Decimal]] = {}
        self._seq = 0

    async def available_credits(self, owner: str) -> Decimal:
        return net_ledger_delta([e for e in self.entries if e.owner == owner])

    async def reserve(
        self, owner: str, amount: Decimal, *, task_id: str, ref: str = ""
    ) -> str:
        _ = (task_id, ref)
        avail = net_ledger_delta([e for e in self.entries if e.owner == owner])
        if avail < amount:
            raise RuntimeError("Insufficient credits")
        self._seq += 1
        hid = f"hold-{self._seq}"
        self._holds[hid] = (owner, amount)
        self.entries.append(
            LedgerEntry(owner=owner, kind=LedgerKind.hold, amount=amount, ref=hid)
        )
        return hid

    async def settle(
        self, hold_id: str, actual_amount: Decimal, *, ref: str = ""
    ) -> Decimal:
        _ = ref
        owner, held = self._holds.pop(hold_id)
        settled = min(held, actual_amount)
        self.entries.append(
            LedgerEntry(
                owner=owner, kind=LedgerKind.release, amount=held, ref=f"{hold_id}:rel"
            )
        )
        self.entries.append(
            LedgerEntry(
                owner=owner,
                kind=LedgerKind.consume,
                amount=settled,
                ref=f"{hold_id}:use",
            )
        )
        return settled

    async def release(self, hold_id: str, *, ref: str = "") -> Decimal:
        _ = ref
        owner, held = self._holds.pop(hold_id)
        self.entries.append(
            LedgerEntry(owner=owner, kind=LedgerKind.release, amount=held, ref=hold_id)
        )
        return held


@pytest.mark.integration
@pytest.mark.asyncio
async def test_render_pipeline_timeline_to_output_and_credits(tmp_path: Path) -> None:
    spec = TimelineSpec(
        width=1280,
        height=720,
        fps=30,
        clips=[
            TimelineClip(source_path="media/intro.mp4", start_ms=0, end_ms=2500),
            TimelineClip(source_path="media/body.mp4", start_ms=500, end_ms=4000),
        ],
        overlays=[TimelineOverlay(text="Demo Title", start_ms=0, end_ms=2000)],
    )
    out_file = tmp_path / "rendered.mp4"
    argv = FfmpegGraphBuilder().build_argv(spec, str(out_file))
    assert argv[0] == "ffmpeg"
    assert "scale=1280:720,fps=30" in argv
    assert str(out_file) == argv[-1]

    store = _InMemoryCreditStore(Decimal("50.00"))
    billing = BillingFlow(store)
    handle, start = await billing.start_task(
        owner="org-1", task_id="task-render-1", estimated_credits=Decimal("10.00")
    )
    assert handle is not None
    assert start.status == TaskStatus.running

    queue = RenderQueue()
    job = RenderJob(
        task_id="task-render-1",
        timeline_spec=spec.model_dump(),
        cost=Decimal("4.500000"),
    )
    queued = queue.enqueue(job)
    assert queued.state == RenderJobState.queued

    running = queue.start(queued.job_id)
    assert running.state == RenderJobState.running
    assert queue.update_progress(queued.job_id, 0.5) == 0.5

    # Simulate rendered output artifact written by ffmpeg worker
    out_file.write_bytes(b"ftypmp42-rendered-bytes")
    completed = queue.complete(queued.job_id, f"s3://renders/{out_file.name}")
    assert completed.state == RenderJobState.completed
    assert completed.output_key == "s3://renders/rendered.mp4"
    assert queue.get_progress(queued.job_id) == 1.0

    finish = await billing.finish_task(handle, actual_credits=job.cost)
    assert finish.status == TaskStatus.done
    remaining = net_ledger_delta(store.entries)
    assert remaining == Decimal("45.500000")
