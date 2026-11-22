"""Unit tests for packages/agent_core/orchestration/executor.py."""

from __future__ import annotations

from typing import Any

import pytest

from packages.agent_core.orchestration.executor import GraphExecutor
from packages.agent_core.orchestration.graph import SubtaskNode, WorkflowGraph


@pytest.mark.asyncio
async def test_graph_executor_respects_order_and_tolerates_partial_failure() -> None:
    g = WorkflowGraph()
    g.add_node("a", "Step A")
    g.add_node("b", "Step B (fails)", depends_on=["a"])
    g.add_node("c", "Step C (independent)", depends_on=["a"])

    async def runner(node: SubtaskNode, deps: dict[str, Any]) -> str:
        if node.id == "b":
            raise RuntimeError("boom")
        return f"ok:{node.id}:{deps.get('a', '')}"

    res = await GraphExecutor(max_concurrency=2, tolerate_failures=True).execute(
        g, runner
    )
    assert res.ok is False
    assert res.execution_order[0] == "a"
    assert res.outcomes["a"].ok is True
    assert res.outcomes["b"].ok is False
    assert res.outcomes["c"].ok is True
