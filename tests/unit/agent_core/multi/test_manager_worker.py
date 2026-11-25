"""Unit tests for packages.agent_core.multi.manager_worker."""

from __future__ import annotations

from packages.agent_core.multi.manager_worker import (
    ManagerWorkerCoordinator,
    WorkerAssignment,
)


async def test_manager_continues_when_some_workers_fail() -> None:
    """Partial worker failures are isolated and successful outputs are kept."""
    coord = ManagerWorkerCoordinator()

    async def worker(item: WorkerAssignment) -> str:
        if item.worker_id == "w2":
            raise RuntimeError("transient worker error")
        return f"ok:{item.payload}"

    summary = await coord.execute(
        assignments=[
            WorkerAssignment(worker_id="w1", payload="a"),
            WorkerAssignment(worker_id="w2", payload="b"),
            WorkerAssignment(worker_id="w3", payload="c"),
        ],
        worker_fn=worker,
    )
    assert [r.worker_id for r in summary.completed] == ["w1", "w3"]
    assert [r.worker_id for r in summary.failed] == ["w2"]
    assert "2/3" in summary.review_note
