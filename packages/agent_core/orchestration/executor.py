"""Bounded DAG subtask executor running ready nodes concurrently.

Callers: agent_core/orchestration/__init__.py, agent_core/subagent_manager.py.
Constraints: Respects dependency order, concurrency cap, and partial failure mode.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from packages.agent_core.orchestration.graph import SubtaskNode, WorkflowGraph

NodeRunner = Callable[[SubtaskNode, dict[str, Any]], Awaitable[Any]]


@dataclass(frozen=True, slots=True)
class NodeOutcome:
    """Outcome of executing a single WorkflowGraph node."""

    node_id: str
    ok: bool
    output: Any = None
    error: str | None = None


@dataclass(slots=True)
class GraphExecutionResult:
    """Aggregated outcome of executing an entire WorkflowGraph."""

    ok: bool
    outcomes: dict[str, NodeOutcome] = field(default_factory=dict)
    execution_order: list[str] = field(default_factory=list)


class GraphExecutor:
    """Execute a WorkflowGraph DAG with bounded concurrency."""

    def __init__(
        self,
        *,
        max_concurrency: int = 4,
        tolerate_failures: bool = True,
    ) -> None:
        if max_concurrency <= 0:
            raise ValueError("max_concurrency must be positive")
        self._max_concurrency = max_concurrency
        self._tolerate_failures = tolerate_failures

    async def execute(
        self, graph: WorkflowGraph, runner: NodeRunner
    ) -> GraphExecutionResult:
        """Run all reachable nodes in dependency order."""
        graph.validate()
        all_ids = set(graph.nodes.keys())
        completed: set[str] = set()
        failed: set[str] = set()
        outcomes: dict[str, NodeOutcome] = {}
        order: list[str] = []
        outputs_map: dict[str, Any] = {}
        sem = asyncio.Semaphore(self._max_concurrency)

        async def _run_node(node: SubtaskNode) -> NodeOutcome:
            async with sem:
                dep_results = {dep: outputs_map.get(dep) for dep in node.depends_on}
                try:
                    out = await runner(node, dep_results)
                    return NodeOutcome(node_id=node.id, ok=True, output=out)
                except Exception as exc:
                    return NodeOutcome(node_id=node.id, ok=False, error=str(exc))

        while len(completed) + len(failed) < len(all_ids):
            ready = [
                n
                for n in graph.ready_nodes(completed | failed, set())
                if not any(dep in failed for dep in n.depends_on)
            ]
            if not ready:
                for nid in sorted(all_ids - completed - failed):
                    outcomes[nid] = NodeOutcome(
                        node_id=nid, ok=False, error="Skipped due to failed dependency"
                    )
                    failed.add(nid)
                break

            batch_outcomes = await asyncio.gather(*(_run_node(n) for n in ready))
            for outcome in batch_outcomes:
                outcomes[outcome.node_id] = outcome
                order.append(outcome.node_id)
                if outcome.ok:
                    completed.add(outcome.node_id)
                    outputs_map[outcome.node_id] = outcome.output
                else:
                    failed.add(outcome.node_id)
                    if not self._tolerate_failures:
                        return GraphExecutionResult(
                            ok=False, outcomes=outcomes, execution_order=order
                        )

        return GraphExecutionResult(
            ok=len(failed) == 0,
            outcomes=outcomes,
            execution_order=order,
        )
