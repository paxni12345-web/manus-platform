"""Unit tests for packages.agent_core.multi.dag_scheduler."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.agent_core.multi.dag_scheduler import (
    CyclicDagError,
    DagScheduler,
    NodeExecutionResult,
)
from packages.contracts.multi import AgentRunStatus, TeamSpec


def test_cyclic_dag_is_rejected_before_execution() -> None:
    """Cyclic dependencies raise CyclicDagError during validation."""
    with pytest.raises(CyclicDagError):
        DagScheduler.validate_dag(
            ["a", "b", "c"],
            {"a": ["c"], "b": ["a"], "c": ["b"]},
        )


async def test_dag_scheduler_runs_waves_and_tracks_cost() -> None:
    """Independent nodes run in the same wave and dependent nodes follow."""
    team = TeamSpec(
        task_id="tsk_1",
        goal="Analyze and summarize",
        rationale="Two researchers feed one reviewer.",
        roles=["research_a", "research_b", "reviewer"],
        dependencies={"reviewer": ["research_a", "research_b"]},
        total_budget_usd=Decimal("1.000000"),
    )
    executed: list[str] = []

    async def runner(node_id: str) -> NodeExecutionResult:
        executed.append(node_id)
        return NodeExecutionResult(
            node_id=node_id,
            status=AgentRunStatus.completed,
            output=f"done:{node_id}",
            cost_usd=Decimal("0.100000"),
        )

    report = await DagScheduler().execute(team=team, runner=runner)
    assert report.waves == [["research_a", "research_b"], ["reviewer"]]
    assert executed[-1] == "reviewer"
    assert report.total_cost_usd == Decimal("0.300000")
    assert report.budget_exceeded is False
