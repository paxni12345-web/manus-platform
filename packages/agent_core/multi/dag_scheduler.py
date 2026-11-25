"""DAG scheduler executing multi-agent waves under concurrency and budget caps."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from packages.contracts.multi import AgentRunStatus, TeamSpec


class CyclicDagError(ValueError):
    """Raised when a team dependency graph contains a cycle or unknown node."""


@dataclass(frozen=True, slots=True)
class NodeExecutionResult:
    """Result returned by a single scheduled role node."""

    node_id: str
    status: AgentRunStatus
    output: Any = None
    cost_usd: Decimal = Decimal("0")
    error: str | None = None


@dataclass(frozen=True, slots=True)
class DagExecutionReport:
    """Summary of all executed DAG waves, node outcomes, and total cost."""

    waves: list[list[str]]
    results: dict[str, NodeExecutionResult]
    total_cost_usd: Decimal
    budget_exceeded: bool = False


class DagScheduler:
    """Topologically validates and executes a TeamSpec dependency DAG."""

    @staticmethod
    def validate_dag(
        nodes: Iterable[str],
        dependencies: dict[str, list[str]],
    ) -> list[list[str]]:
        """Validate acyclicity via Kahn's algorithm and return parallel waves."""
        node_list = list(dict.fromkeys(nodes))
        node_set = set(node_list)
        in_degree: dict[str, int] = {node: 0 for node in node_list}
        dependents: dict[str, list[str]] = {node: [] for node in node_list}

        for node, deps in dependencies.items():
            if node not in node_set:
                raise CyclicDagError(f"Dependency references unknown node {node!r}.")
            for dep in deps:
                if dep not in node_set:
                    raise CyclicDagError(
                        f"Node {node!r} depends on unknown node {dep!r}."
                    )
                if dep == node:
                    raise CyclicDagError(f"Self-dependency cycle on node {node!r}.")
                in_degree[node] += 1
                dependents[dep].append(node)

        ready = [node for node in node_list if in_degree[node] == 0]
        waves: list[list[str]] = []
        visited = 0

        while ready:
            current_wave = list(ready)
            waves.append(current_wave)
            next_ready: list[str] = []
            for node in current_wave:
                visited += 1
                for child in dependents[node]:
                    in_degree[child] -= 1
                    if in_degree[child] == 0:
                        next_ready.append(child)
            ready = next_ready

        if visited != len(node_list):
            raise CyclicDagError("Team dependency graph contains a cycle.")
        return waves

    async def execute(
        self,
        *,
        team: TeamSpec,
        runner: Callable[[str], Awaitable[NodeExecutionResult]],
        max_concurrency: int | None = None,
    ) -> DagExecutionReport:
        """Execute validated DAG waves in parallel under concurrency and budget caps."""
        waves = self.validate_dag(team.roles, team.dependencies)
        limit = min(max_concurrency or team.max_width, team.max_width)
        semaphore = asyncio.Semaphore(max(1, limit))
        results: dict[str, NodeExecutionResult] = {}
        total_cost = Decimal("0")
        budget_exceeded = False

        async def _run_node(node_id: str) -> NodeExecutionResult:
            async with semaphore:
                return await runner(node_id)

        for wave in waves:
            if total_cost >= team.total_budget_usd:
                budget_exceeded = True
                for node_id in wave:
                    results[node_id] = NodeExecutionResult(
                        node_id=node_id,
                        status=AgentRunStatus.cancelled,
                        error="Team budget exhausted before wave execution.",
                    )
                continue

            wave_outcomes = await asyncio.gather(*(_run_node(node) for node in wave))
            for outcome in wave_outcomes:
                results[outcome.node_id] = outcome
                total_cost += outcome.cost_usd

        return DagExecutionReport(
            waves=waves,
            results=results,
            total_cost_usd=total_cost,
            budget_exceeded=budget_exceeded,
        )


__all__ = [
    "CyclicDagError",
    "DagExecutionReport",
    "DagScheduler",
    "NodeExecutionResult",
]
