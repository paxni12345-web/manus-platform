"""Cycle-checked WorkflowGraph DAG for subtask dependency orchestration.

Callers: agent_core/orchestration/executor.py, agent_core/orchestration/__init__.py.
Constraints: Rejects cycles and missing dependency references via Kahn's algorithm.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any


class CycleDetectedError(ValueError):
    """Raised when a WorkflowGraph contains a dependency cycle."""


@dataclass(frozen=True, slots=True)
class SubtaskNode:
    """Single subtask node in a WorkflowGraph."""

    id: str
    task: str
    depends_on: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


class WorkflowGraph:
    """Directed Acyclic Graph (DAG) of subtasks with topological ordering."""

    def __init__(self) -> None:
        self._nodes: dict[str, SubtaskNode] = {}

    def add_node(
        self,
        node_id: str,
        task: str,
        *,
        depends_on: tuple[str, ...] | list[str] = (),
        metadata: dict[str, Any] | None = None,
    ) -> SubtaskNode:
        """Register a subtask node in the graph."""
        if not node_id or not node_id.strip():
            raise ValueError("node_id must not be empty")
        if node_id in self._nodes:
            raise ValueError(f"Duplicate node_id: {node_id!r}")
        node = SubtaskNode(
            id=node_id,
            task=task,
            depends_on=tuple(depends_on),
            metadata=dict(metadata or {}),
        )
        self._nodes[node_id] = node
        return node

    @property
    def nodes(self) -> dict[str, SubtaskNode]:
        """Return mapping of node_id -> SubtaskNode."""
        return dict(self._nodes)

    def validate(self) -> list[str]:
        """Validate dependencies and return a topological order of node IDs."""
        for node in self._nodes.values():
            for dep in node.depends_on:
                if dep not in self._nodes:
                    raise ValueError(
                        f"Node {node.id!r} depends on unknown node {dep!r}"
                    )

        in_degree: dict[str, int] = {nid: 0 for nid in self._nodes}
        dependents: dict[str, list[str]] = {nid: [] for nid in self._nodes}
        for node in self._nodes.values():
            for dep in node.depends_on:
                in_degree[node.id] += 1
                dependents[dep].append(node.id)

        queue: deque[str] = deque(nid for nid, deg in in_degree.items() if deg == 0)
        order: list[str] = []
        while queue:
            cur = queue.popleft()
            order.append(cur)
            for nxt in dependents[cur]:
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    queue.append(nxt)

        if len(order) != len(self._nodes):
            raise CycleDetectedError("WorkflowGraph contains a dependency cycle")
        return order

    def ready_nodes(self, completed: set[str], running: set[str]) -> list[SubtaskNode]:
        """Return nodes whose dependencies are all in completed and not yet started."""
        ready: list[SubtaskNode] = []
        for nid, node in self._nodes.items():
            if nid in completed or nid in running:
                continue
            if all(dep in completed for dep in node.depends_on):
                ready.append(node)
        return ready
