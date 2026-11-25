"""Unit tests for packages.agent_core.multi.trace_tree."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.multi.trace_tree import TraceNode, TraceTreeBuilder
from packages.contracts.multi import AgentRunStatus


def test_trace_tree_builds_hierarchy_and_replays_completely() -> None:
    """Replaying a built trace tree visits every node in pre-order."""
    flat = [
        TraceNode(
            agent_id="root",
            parent_id=None,
            role="planner",
            status=AgentRunStatus.completed,
            cost_usd=Decimal("0.10"),
        ),
        TraceNode(
            agent_id="c1",
            parent_id="root",
            role="researcher",
            status=AgentRunStatus.completed,
            cost_usd=Decimal("0.20"),
        ),
        TraceNode(
            agent_id="c2",
            parent_id="root",
            role="coder",
            status=AgentRunStatus.completed,
            cost_usd=Decimal("0.30"),
        ),
        TraceNode(
            agent_id="gc1",
            parent_id="c2",
            role="reviewer",
            status=AgentRunStatus.completed,
            cost_usd=Decimal("0.05"),
        ),
    ]
    roots = TraceTreeBuilder.build(flat)
    assert len(roots) == 1
    assert [c.agent_id for c in roots[0].children] == ["c1", "c2"]

    replayed = TraceTreeBuilder.flatten_replay(roots)
    assert [n.agent_id for n in replayed] == ["root", "c1", "c2", "gc1"]
