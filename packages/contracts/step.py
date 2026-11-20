"""Step execution records, status enums, and parent-chain validation helpers.

Callers: Agent loop step_runner, DB step repository, and subagent trace builders.
Constraints: seq >= 1; steps cannot reference themselves as parent_step_id.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from packages.contracts.common import JsonDict, Money, StepId, TaskId
from packages.contracts.tool import ToolResult


class StepStatus(StrEnum):
    """Execution lifecycle status of a single agent step."""

    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


class ToolCallRecord(BaseModel):
    """Recorded tool invocation paired with its execution result and latency."""

    id: str = Field(min_length=1)
    tool: str = Field(min_length=1)
    args: JsonDict = Field(default_factory=dict)
    result: ToolResult | None = None
    duration_ms: int | None = Field(default=None, ge=0)


class Step(BaseModel):
    """Persistent execution step inside a task with nested subagent parent links."""

    id: StepId
    task_id: TaskId
    parent_step_id: StepId | None = None
    seq: int = Field(ge=1)
    tool: str = Field(min_length=1)
    args: JsonDict = Field(default_factory=dict)
    status: StepStatus = StepStatus.pending
    result_ref: str | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: Money = Decimal(0)

    @model_validator(mode="after")
    def _reject_self_parent(self) -> Step:
        if self.parent_step_id is not None and self.parent_step_id == self.id:
            raise ValueError("Step.parent_step_id cannot reference the step itself")
        return self


def validate_step_parent_chain(steps: Sequence[Step]) -> None:
    """Verify all parent_step_id references form an acyclic DAG within the same task."""
    by_id: dict[StepId, Step] = {}
    for step in steps:
        if step.id in by_id:
            raise ValueError(f"Duplicate Step.id in chain: {step.id!r}")
        by_id[step.id] = step

    for step in steps:
        seen: set[StepId] = {step.id}
        curr = step
        while curr.parent_step_id is not None:
            parent = by_id.get(curr.parent_step_id)
            if parent is None:
                raise ValueError(
                    f"Step {curr.id!r} references missing parent "
                    f"{curr.parent_step_id!r}"
                )
            if parent.task_id != step.task_id:
                raise ValueError(
                    f"Step {curr.id!r} parent {parent.id!r} belongs to a different task"
                )
            if parent.id in seen:
                raise ValueError(
                    f"Cycle detected in step parent chain at {parent.id!r}"
                )
            seen.add(parent.id)
            curr = parent


__all__ = ["Step", "StepStatus", "ToolCallRecord", "validate_step_parent_chain"]
