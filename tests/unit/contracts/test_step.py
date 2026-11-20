"""Unit tests for Step, StepStatus, ToolCallRecord, and parent chain validation.

Target: packages/contracts/step.py.
Constraints: Rejects self-parenting, missing parents, cross-task links, and cycles.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.step import (
    Step,
    StepStatus,
    ToolCallRecord,
    validate_step_parent_chain,
)
from packages.contracts.tool import ToolResult


def test_step_valid_parent_chain_and_tool_call_record() -> None:
    """Valid multi-level parent_step_id chains pass validate_step_parent_chain."""
    tid = new_task_id()
    s1 = Step(
        id=new_step_id(),
        task_id=tid,
        seq=1,
        tool="spawn_subagent",
        status=StepStatus.completed,
        cost_usd=Decimal("0.01"),
    )
    s2 = Step(
        id=new_step_id(),
        task_id=tid,
        parent_step_id=s1.id,
        seq=2,
        tool="web_search",
        status=StepStatus.completed,
    )
    s3 = Step(
        id=new_step_id(),
        task_id=tid,
        parent_step_id=s2.id,
        seq=3,
        tool="file_write",
        status=StepStatus.running,
    )
    validate_step_parent_chain([s1, s2, s3])

    rec = ToolCallRecord(
        id="call_1",
        tool="web_search",
        args={"query": "ai"},
        result=ToolResult(ok=True, output="results"),
        duration_ms=42,
    )
    assert ToolCallRecord.model_validate_json(rec.model_dump_json()) == rec


def test_step_rejects_self_parent_and_cycle_or_cross_task_chains() -> None:
    """Step rejects self-parent; validate_step_parent_chain detects cycles/orphans."""
    tid = new_task_id()
    sid = new_step_id()
    with pytest.raises(ValidationError):
        Step(id=sid, task_id=tid, parent_step_id=sid, seq=1, tool="shell_exec")

    a_id, b_id = new_step_id(), new_step_id()
    step_a = Step(id=a_id, task_id=tid, parent_step_id=b_id, seq=1, tool="a")
    step_b = Step(id=b_id, task_id=tid, parent_step_id=a_id, seq=2, tool="b")
    with pytest.raises(ValueError, match="Cycle"):
        validate_step_parent_chain([step_a, step_b])

    orphan = Step(
        id=new_step_id(),
        task_id=tid,
        parent_step_id=new_step_id(),
        seq=1,
        tool="x",
    )
    with pytest.raises(ValueError, match="missing parent"):
        validate_step_parent_chain([orphan])

    other_parent = Step(id=new_step_id(), task_id=new_task_id(), seq=1, tool="p")
    cross_child = Step(
        id=new_step_id(),
        task_id=tid,
        parent_step_id=other_parent.id,
        seq=2,
        tool="c",
    )
    with pytest.raises(ValueError, match="different task"):
        validate_step_parent_chain([other_parent, cross_child])
