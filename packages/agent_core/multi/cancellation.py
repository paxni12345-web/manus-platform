"""Hierarchical team cancellation propagating from parent to all descendants."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable


class CancellationTree:
    """Tracks parent-child agent relationships and cancels subtrees recursively."""

    def __init__(self) -> None:
        self._children: dict[str, list[str]] = defaultdict(list)
        self._tasks: dict[str, asyncio.Task[object]] = {}
        self._hooks: dict[str, list[Callable[[], None]]] = defaultdict(list)
        self._cancelled: set[str] = set()

    def register(
        self,
        agent_id: str,
        *,
        parent_id: str | None = None,
        task: asyncio.Task[object] | None = None,
        on_cancel: Callable[[], None] | None = None,
    ) -> None:
        """Register an agent node, optional parent link, asyncio Task, and hook."""
        if parent_id is not None and agent_id not in self._children[parent_id]:
            self._children[parent_id].append(agent_id)
        if task is not None:
            self._tasks[agent_id] = task
        if on_cancel is not None:
            self._hooks[agent_id].append(on_cancel)

    def is_cancelled(self, agent_id: str) -> bool:
        """Return True if agent_id has been cancelled."""
        return agent_id in self._cancelled

    async def cancel_subtree(self, root_id: str) -> list[str]:
        """Cancel root_id and all descendants, awaiting cancelled tasks."""
        ordered: list[str] = []
        stack = [root_id]
        visited: set[str] = set()

        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            ordered.append(current)
            for child in self._children.get(current, []):
                stack.append(child)

        tasks_to_await: list[asyncio.Task[object]] = []
        for node_id in ordered:
            self._cancelled.add(node_id)
            for hook in self._hooks.get(node_id, []):
                hook()
            task = self._tasks.get(node_id)
            if task is not None and not task.done():
                task.cancel()
                tasks_to_await.append(task)

        if tasks_to_await:
            await asyncio.gather(*tasks_to_await, return_exceptions=True)

        return ordered


__all__ = ["CancellationTree"]
