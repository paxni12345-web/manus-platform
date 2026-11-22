"""Unit tests for packages/agent_core/orchestration/graph.py."""

from __future__ import annotations

import pytest

from packages.agent_core.orchestration.graph import CycleDetectedError, WorkflowGraph


def test_workflow_graph_topological_order_and_cycle_rejection() -> None:
    g = WorkflowGraph()
    g.add_node("a", "Fetch data")
    g.add_node("b", "Analyze", depends_on=["a"])
    g.add_node("c", "Report", depends_on=["b"])
    assert g.validate() == ["a", "b", "c"]

    cyclic = WorkflowGraph()
    cyclic.add_node("x", "X", depends_on=["y"])
    cyclic.add_node("y", "Y", depends_on=["x"])
    with pytest.raises(CycleDetectedError):
        cyclic.validate()
