"""Integration tests for spawn_subagent -> ToolExecutor -> SubagentManager flow."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from packages.agent_core.budget import BudgetTracker
from packages.agent_core.event_emitter import EventEmitter, InMemoryEventRepo
from packages.agent_core.subagent_manager import SubagentManager, SubagentRunSpec
from packages.agent_core.subagent_roles import MAX_SUBAGENT_DEPTH, resolve_role_tools
from packages.contracts.common import new_task_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.llm import StopReason, ToolUseBlock, Usage
from packages.contracts.task import TaskMode
from packages.contracts.tool import SubagentOutcome
from packages.llm.providers.mock import MockProvider
from packages.observability.cost_tracker import CostTracker
from packages.tools.base import ToolContext
from packages.tools.executor import ToolExecutor
from packages.tools.registry import ToolRegistry
from packages.tools.spawn_subagent import SpawnSubagentTool


@pytest.mark.asyncio
async def test_spawn_subagent_tool_executor_end_to_end_and_cost_tracking(
    tmp_path: Path,
) -> None:
    """spawn_subagent -> ToolExecutor -> SubagentManager writes file and rolls cost."""
    task_id = new_task_id()
    ev_repo = InMemoryEventRepo()
    emitter = EventEmitter(event_repo=ev_repo)
    parent_budget = BudgetTracker(usd=Decimal("1.00"), steps=40, seconds=600)
    cost_tracker = CostTracker()
    cost_tracker.register_task(str(task_id), max_usd=Decimal("1.00"))

    child_provider = MockProvider(
        [
            {
                "content": [
                    ToolUseBlock(
                        id="tu_fw_1",
                        name="file_write",
                        input={
                            "path": "reports/findings.md",
                            "content": "# Research\nOffline fact.\n",
                        },
                    )
                ],
                "stop_reason": StopReason.tool_use,
                "usage": Usage(tokens_in=120, tokens_out=40),
            },
            "Saved verified findings to reports/findings.md.",
        ]
    )
    manager = SubagentManager(
        task_id=task_id,
        parent_budget=parent_budget,
        cost_tracker=cost_tracker,
        emitter=emitter,
        mode=TaskMode.deep,
        workspace_root=tmp_path,
        llm_provider=child_provider,
    )

    registry = ToolRegistry()
    registry.register(SpawnSubagentTool(subagent_port=manager))
    executor = ToolExecutor(registry, event_emitter=emitter)
    ctx = ToolContext(
        task_id=task_id,
        mode=TaskMode.deep,
        workspace_dir=tmp_path,
        event_emitter=emitter,
        subagent_port=manager,
        extra={"subagent_depth": 0},
    )

    result = await executor.execute(
        "spawn_subagent",
        {
            "role": "researcher",
            "instruction": "Write research findings to reports/findings.md",
            "max_steps": 5,
        },
        ctx,
    )

    assert result.ok is True
    assert isinstance(result.output, dict)
    assert result.output["role"] == "researcher"
    assert "reports/findings.md" in result.output["summary"]
    assert "reports/findings.md" in result.output["paths"]
    assert (tmp_path / "reports" / "findings.md").read_text(encoding="utf-8") == (
        "# Research\nOffline fact.\n"
    )

    event_types = [e.type for e in ev_repo.events]
    assert EventType.tool_call in event_types
    assert EventType.subagent_started in event_types
    assert EventType.subagent_finished in event_types
    assert EventType.tool_result in event_types

    assert manager.total_cost_usd > Decimal("0")
    assert parent_budget.spent_usd == manager.total_cost_usd
    assert cost_tracker.get_spent(str(task_id)) == manager.total_cost_usd
    assert len(manager.records) == 1


@pytest.mark.asyncio
async def test_spawn_subagent_role_tool_scoping_and_depth_guard(
    tmp_path: Path,
) -> None:
    """Enforces role tool scoping, isolated coder workspace, and depth <= 2."""
    captured_specs: list[SubagentRunSpec] = []

    async def _inspect_runner(spec: SubagentRunSpec) -> SubagentOutcome:
        captured_specs.append(spec)
        return SubagentOutcome(
            subagent_id=spec.subagent_id,
            role=spec.role.name,
            ok=True,
            summary=f"Inspected {spec.role.name}",
            steps_used=1,
            cost_usd=Decimal("0.01"),
        )

    manager = SubagentManager(workspace_root=tmp_path, runner=_inspect_runner)
    registry = ToolRegistry()
    registry.register(SpawnSubagentTool(subagent_port=manager))
    executor = ToolExecutor(registry)

    res_rev = await executor.execute(
        "spawn_subagent",
        {"role": "reviewer", "instruction": "Audit workspace"},
        ToolContext(
            task_id=new_task_id(), mode=TaskMode.deep, extra={"subagent_depth": 0}
        ),
    )
    assert res_rev.ok is True
    assert "file_write" not in captured_specs[0].allowed_tools
    assert "spawn_subagent" not in captured_specs[0].allowed_tools
    assert captured_specs[0].workspace_dir == tmp_path

    res_code = await executor.execute(
        "spawn_subagent",
        {"role": "coder", "instruction": "Build module"},
        ToolContext(
            task_id=new_task_id(), mode=TaskMode.deep, extra={"subagent_depth": 0}
        ),
    )
    assert res_code.ok is True
    assert "shell_exec" in captured_specs[1].allowed_tools
    assert "deploy_site" not in captured_specs[1].allowed_tools
    assert (
        captured_specs[1].workspace_dir
        == tmp_path / ".subagents" / captured_specs[1].subagent_id
    )

    # Depth == MAX_SUBAGENT_DEPTH (2) is rejected by SpawnSubagentTool.
    denied = await executor.execute(
        "spawn_subagent",
        {"role": "researcher", "instruction": "Too deep"},
        ToolContext(
            task_id=new_task_id(),
            mode=TaskMode.deep,
            extra={"subagent_depth": MAX_SUBAGENT_DEPTH},
        ),
    )
    assert denied.ok is False
    assert denied.error is not None
    assert denied.error.code == ErrorCode.TOOL_POLICY_DENIED
    assert len(captured_specs) == 2
    assert "spawn_subagent" not in resolve_role_tools("coder", subagent_depth=1)
