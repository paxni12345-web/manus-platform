"""Unit tests for packages/agent_core/subagent_manager.py."""

from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path

import pytest

from packages.agent_core.budget import BudgetTracker
from packages.agent_core.cancel_token import CancelToken
from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.subagent_manager import SubagentManager, SubagentRunSpec
from packages.agent_core.subagent_roles import MAX_SUBAGENT_DEPTH
from packages.contracts.common import FileId, TaskId, new_task_id
from packages.contracts.files import FileRef
from packages.contracts.tool import SubagentOutcome
from packages.llm.providers.mock import MockProvider
from packages.observability.cost_tracker import CostTracker


@pytest.mark.asyncio
async def test_subagent_manager_enforces_depth_and_concurrency_limits(
    deterministic_env: object,
) -> None:
    """Rejects spawns past max_depth and bounds/guards concurrent subagent runs."""
    _ = deterministic_env
    too_deep = SubagentManager(current_depth=MAX_SUBAGENT_DEPTH)
    res_deep = await too_deep.spawn("researcher", "Deep task")
    assert res_deep.ok is False
    assert "depth" in res_deep.summary.lower()

    async def _slow_runner(spec: SubagentRunSpec) -> SubagentOutcome:
        await asyncio.sleep(0.03)
        return SubagentOutcome(
            subagent_id=spec.subagent_id,
            role=spec.role.name,
            ok=True,
            summary=f"Finished {spec.instruction}",
            steps_used=2,
            cost_usd=Decimal("0.01"),
        )

    bounded = SubagentManager(max_concurrent=2, runner=_slow_runner)
    outcomes = await asyncio.gather(
        *(bounded.spawn("researcher", f"Query {i}") for i in range(5))
    )
    assert all(o.ok for o in outcomes)
    assert bounded.peak_concurrent <= 2

    gate = asyncio.Event()

    async def _blocking_runner(spec: SubagentRunSpec) -> SubagentOutcome:
        await gate.wait()
        return SubagentOutcome(
            subagent_id=spec.subagent_id, role=spec.role.name, ok=True, summary="ok"
        )

    strict = SubagentManager(
        max_concurrent=1, fail_on_concurrency_limit=True, runner=_blocking_runner
    )
    first_task = asyncio.create_task(strict.spawn("coder", "First"))
    await asyncio.sleep(0.01)
    rejected = await strict.spawn("coder", "Second")
    gate.set()
    first = await first_task
    assert first.ok is True
    assert rejected.ok is False
    assert "concurrent" in rejected.summary.lower()


@pytest.mark.asyncio
async def test_subagent_manager_rolls_up_cost_and_aggregates_artifacts(
    deterministic_env: object,
) -> None:
    """Rolls child USD cost into parent BudgetTracker and CostTracker."""
    _ = deterministic_env
    tid = new_task_id()
    parent_budget = BudgetTracker(usd=Decimal("1.00"), steps=40, seconds=600)
    cost_tracker = CostTracker()
    cost_tracker.register_task(str(tid), max_usd=Decimal("1.00"))
    parent_state = AgentRuntimeState(task_id=tid)

    async def _costly_runner(spec: SubagentRunSpec) -> SubagentOutcome:
        ref = FileRef(
            id=FileId("01HZZZZZZZZZZZZZZZZZZZZZZ1"),
            task_id=TaskId(str(tid)),
            path=f"notes/{spec.role.name}.md",
            mime="text/markdown",
            size=64,
            storage_key=f"tasks/{tid}/notes/{spec.role.name}.md",
        )
        return SubagentOutcome(
            subagent_id=spec.subagent_id,
            role=spec.role.name,
            ok=True,
            summary=f"{spec.role.name} summary",
            artifacts=[ref],
            steps_used=4,
            cost_usd=Decimal("0.08"),
        )

    mgr = SubagentManager(
        task_id=tid,
        parent_state=parent_state,
        parent_budget=parent_budget,
        cost_tracker=cost_tracker,
        runner=_costly_runner,
    )
    o1 = await mgr.spawn("researcher", "Gather sources")
    o2 = await mgr.spawn("reviewer", "Check findings")

    assert o1.ok and o2.ok
    assert mgr.total_cost_usd == Decimal("0.16")
    assert parent_budget.spent_usd == Decimal("0.16")
    assert cost_tracker.get_spent(str(tid)) == Decimal("0.16")
    assert len(parent_state.subagents) == 2

    agg = mgr.aggregate_outcomes()
    assert agg["count"] == 2
    assert agg["succeeded"] == 2
    assert agg["total_steps"] == 8
    assert agg["artifacts"] == ["notes/researcher.md", "notes/reviewer.md"]

    exhausted_budget = BudgetTracker(usd=Decimal("0.10"), spent_usd=Decimal("0.10"))
    blocked = SubagentManager(parent_budget=exhausted_budget, runner=_costly_runner)
    fail_out = await blocked.spawn("researcher", "Should fail")
    assert fail_out.ok is False
    assert "budget" in fail_out.summary.lower()


@pytest.mark.asyncio
async def test_subagent_manager_cancels_children_and_runs_isolated_default_child(
    tmp_path: Path, deterministic_env: object
) -> None:
    """Cancels active descendants and runs isolated default AgentLoop."""
    _ = deterministic_env
    parent_tok = CancelToken("task_cancel_1")
    started = asyncio.Event()

    async def _cancellable_runner(spec: SubagentRunSpec) -> SubagentOutcome:
        started.set()
        await spec.cancel_token.wait()
        spec.cancel_token.raise_if_cancelled()
        return SubagentOutcome(
            subagent_id=spec.subagent_id,
            role=spec.role.name,
            ok=True,
            summary="unreachable",
        )

    mgr = SubagentManager(cancel_token=parent_tok, runner=_cancellable_runner)
    spawn_task = asyncio.create_task(mgr.spawn("coder", "Long work"))
    await started.wait()
    cancelled_count = await mgr.cancel_all("user_stop")
    res = await spawn_task
    assert cancelled_count >= 0
    assert res.ok is False
    assert "cancel" in res.summary.lower()

    default_mgr = SubagentManager(
        workspace_root=tmp_path,
        llm_provider=MockProvider(["Isolated child result."]),
    )
    out = await default_mgr.spawn("researcher", "Summarize local notes", max_steps=3)
    assert out.ok is True
    assert "Isolated child result." in out.summary
    assert out.steps_used == 1
    assert out.cost_usd > Decimal("0")
