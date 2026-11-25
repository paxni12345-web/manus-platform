"""Unit tests for packages.agent_core.multi.cancellation."""

from __future__ import annotations

import asyncio

from packages.agent_core.multi.cancellation import CancellationTree


async def test_hierarchical_cancellation_leaves_no_dangling_tasks() -> None:
    """Cancelling a parent cancels all child and grandchild tasks cleanly."""
    tree = CancellationTree()
    cleaned: list[str] = []

    async def worker() -> None:
        await asyncio.sleep(60)

    root_task: asyncio.Task[object] = asyncio.create_task(worker())
    child_task: asyncio.Task[object] = asyncio.create_task(worker())
    grandchild_task: asyncio.Task[object] = asyncio.create_task(worker())

    tree.register("root", task=root_task, on_cancel=lambda: cleaned.append("root"))
    tree.register(
        "child",
        parent_id="root",
        task=child_task,
        on_cancel=lambda: cleaned.append("child"),
    )
    tree.register(
        "grandchild",
        parent_id="child",
        task=grandchild_task,
        on_cancel=lambda: cleaned.append("grandchild"),
    )

    cancelled_ids = await tree.cancel_subtree("root")
    assert set(cancelled_ids) == {"root", "child", "grandchild"}
    assert set(cleaned) == {"root", "child", "grandchild"}
    assert root_task.done() and child_task.done() and grandchild_task.done()
