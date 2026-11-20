"""Unit tests for Checkpoint, AgentStateSnapshot, and version migration chain.

Target: packages/contracts/checkpoint.py.
Constraints: Validates v0 -> v1 migration and rejects unsupported state versions.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.checkpoint import (
    CURRENT_STATE_VERSION,
    AgentStateSnapshot,
    Checkpoint,
    migrate_checkpoint,
)
from packages.contracts.common import new_task_id
from packages.contracts.llm import LLMMessage, LLMRole, ToolUseBlock
from packages.contracts.plan import Plan, TodoItem, TodoStatus


def test_checkpoint_defaults_and_mid_step_tool_use_snapshot() -> None:
    """Checkpoint defaults to state_version=1 and preserves mid-step tool_use state."""
    tid = new_task_id()
    snap = AgentStateSnapshot(
        task_id=tid,
        step_seq=2,
        plan=Plan(items=[TodoItem(id="1", text="Run", status=TodoStatus.in_progress)]),
        messages=[
            LLMMessage(
                role=LLMRole.assistant,
                content=[ToolUseBlock(id="tu_1", name="shell_exec", input={})],
            )
        ],
        spent_usd=Decimal("0.04"),
    )
    ckpt = Checkpoint(task_id=tid, step_seq=2, state=snap)
    assert ckpt.state_version == CURRENT_STATE_VERSION
    reloaded = Checkpoint.model_validate_json(ckpt.model_dump_json())
    assert reloaded == ckpt


def test_migrate_checkpoint_upgrades_legacy_v0_state() -> None:
    """migrate_checkpoint upgrades legacy v0 state with todos and numeric cost to v1."""
    tid = str(new_task_id())
    legacy_raw = {
        "task_id": tid,
        "step_seq": 3,
        "state_version": 0,
        "state": {
            "todos": [{"id": "t1", "text": "Legacy step", "status": "done"}],
            "spent_usd": 0.12,
        },
    }
    upgraded = migrate_checkpoint(legacy_raw)
    assert upgraded.state_version == CURRENT_STATE_VERSION
    assert upgraded.state.task_id == tid
    assert upgraded.state.step_seq == 3
    assert upgraded.state.plan.items[0].text == "Legacy step"
    assert upgraded.state.spent_usd == Decimal("0.12")


@pytest.mark.parametrize("bad_type_version", ["1", True])
def test_migrate_checkpoint_rejects_non_int_state_versions(
    bad_type_version: object,
) -> None:
    """migrate_checkpoint raises TypeError for non-integer state_version values."""
    with pytest.raises(TypeError):
        migrate_checkpoint(
            {
                "task_id": str(new_task_id()),
                "step_seq": 1,
                "state_version": bad_type_version,
                "state": {},
            }
        )


@pytest.mark.parametrize("bad_range_version", [-1, 99])
def test_migrate_checkpoint_rejects_unsupported_state_versions(
    bad_range_version: int,
) -> None:
    """migrate_checkpoint raises ValueError for unsupported numeric versions."""
    with pytest.raises(ValueError):
        migrate_checkpoint(
            {
                "task_id": str(new_task_id()),
                "step_seq": 1,
                "state_version": bad_range_version,
                "state": {},
            }
        )
