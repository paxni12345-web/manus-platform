"""Hierarchical trace tree builder for team replay and UI visualization."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from packages.contracts.multi import AgentRunStatus


@dataclass(slots=True)
class TraceNode:
    """Single node in an agent execution trace tree."""

    agent_id: str
    parent_id: str | None
    role: str
    status: AgentRunStatus
    cost_usd: Decimal = Decimal("0")
    started_at: datetime | None = None
    ended_at: datetime | None = None
    children: list[TraceNode] = field(default_factory=list)


class TraceTreeBuilder:
    """Builds and replays hierarchical multi-agent execution trees."""

    @staticmethod
    def build(nodes: list[TraceNode]) -> list[TraceNode]:
        """Link parent-child relationships and return root TraceNodes."""
        by_id: dict[str, TraceNode] = {}
        for node in nodes:
            by_id[node.agent_id] = TraceNode(
                agent_id=node.agent_id,
                parent_id=node.parent_id,
                role=node.role,
                status=node.status,
                cost_usd=node.cost_usd,
                started_at=node.started_at,
                ended_at=node.ended_at,
                children=[],
            )

        roots: list[TraceNode] = []
        for node in by_id.values():
            if node.parent_id is not None and node.parent_id in by_id:
                by_id[node.parent_id].children.append(node)
            else:
                roots.append(node)
        return roots

    @staticmethod
    def flatten_replay(roots: list[TraceNode]) -> list[TraceNode]:
        """Flatten trace trees in pre-order for deterministic UI replay."""
        ordered: list[TraceNode] = []
        stack = list(reversed(roots))
        while stack:
            current = stack.pop()
            ordered.append(current)
            for child in reversed(current.children):
                stack.append(child)
        return ordered


__all__ = ["TraceNode", "TraceTreeBuilder"]
