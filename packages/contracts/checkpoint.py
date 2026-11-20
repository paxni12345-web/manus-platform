"""Checkpoint envelope, AgentStateSnapshot schema, and version migration chain.

Callers: agent_core checkpointer, context serializer, and worker crash recovery.
Constraints: migrate_checkpoint(raw) upgrades older state_version payloads to v1 safely.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from copy import deepcopy
from decimal import Decimal
from typing import Any, Final

from pydantic import BaseModel, Field, model_validator

from packages.contracts.common import ApprovalId, JsonDict, Money, TaskId, UtcDateTime
from packages.contracts.llm import LLMMessage, validate_tool_pairs
from packages.contracts.plan import Plan, TodoItem
from packages.contracts.task import TaskStatus

CURRENT_STATE_VERSION: Final[int] = 1


class PendingAsk(BaseModel):
    """Pending user interaction or approval state held across task suspension."""

    question: str
    options: list[str] = Field(default_factory=list)
    allow_free_text: bool = True
    approval_id: ApprovalId | None = None


class SubagentStateRef(BaseModel):
    """Lightweight summary reference of a spawned subagent in checkpoint state."""

    subagent_id: str = Field(min_length=1)
    role: str = Field(min_length=1)
    status: str = Field(min_length=1)
    summary: str | None = None


class AgentStateSnapshot(BaseModel):
    """Serializable snapshot of the agent loop state persisted after each step."""

    task_id: TaskId
    status: TaskStatus = TaskStatus.running
    messages: list[LLMMessage] = Field(default_factory=list)
    plan: Plan = Field(default_factory=Plan)
    step_seq: int = Field(default=0, ge=0)
    spent_usd: Money = Decimal(0)
    elapsed_seconds: int = Field(default=0, ge=0)
    pending_ask: PendingAsk | None = None
    subagents: list[SubagentStateRef] = Field(default_factory=list)
    notes_summary: str = ""
    artifacts: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_messages(self) -> AgentStateSnapshot:
        validate_tool_pairs(self.messages, require_complete=False)
        return self


class Checkpoint(BaseModel):
    """Versioned task checkpoint wrapping AgentStateSnapshot at a specific step_seq."""

    task_id: TaskId
    step_seq: int = Field(ge=0)
    state_version: int = Field(default=CURRENT_STATE_VERSION, ge=1)
    state: AgentStateSnapshot
    created_at: UtcDateTime | None = None


def _migrate_v0_to_v1(raw: JsonDict) -> JsonDict:
    """Upgrade a legacy v0 checkpoint payload to the v1 Checkpoint schema."""
    data = deepcopy(raw)
    state = dict(data.get("state") or {})

    if "task_id" not in state and "task_id" in data:
        state["task_id"] = data["task_id"]
    if "step_seq" not in state and "step_seq" in data:
        state["step_seq"] = data["step_seq"]
    if "status" not in state:
        state["status"] = TaskStatus.running.value
    if "plan" not in state:
        legacy_todos = state.pop("todos", [])
        items = [TodoItem.model_validate(item).model_dump() for item in legacy_todos]
        state["plan"] = {"items": items}
    if "spent_usd" in state and isinstance(state["spent_usd"], float | int):
        state["spent_usd"] = str(state["spent_usd"])

    data["state"] = state
    data["state_version"] = 1
    return data


_MIGRATIONS: Final[dict[int, Callable[[JsonDict], JsonDict]]] = {
    0: _migrate_v0_to_v1,
}


def migrate_checkpoint(raw: Mapping[str, Any]) -> Checkpoint:
    """Migrate a raw checkpoint dict across versions and validate as Checkpoint."""
    version = raw.get("state_version", 0)
    if isinstance(version, bool) or not isinstance(version, int):
        raise TypeError(f"state_version must be an integer, got {version!r}")
    if version < 0 or version > CURRENT_STATE_VERSION:
        raise ValueError(
            f"Unsupported state_version {version} (max {CURRENT_STATE_VERSION})"
        )

    data: JsonDict = dict(raw)
    while version < CURRENT_STATE_VERSION:
        migrator = _MIGRATIONS.get(version)
        if migrator is None:
            raise ValueError(f"No migration path from state_version={version}")
        data = migrator(data)
        version += 1

    return Checkpoint.model_validate(data)


__all__ = [
    "CURRENT_STATE_VERSION",
    "AgentStateSnapshot",
    "Checkpoint",
    "PendingAsk",
    "SubagentStateRef",
    "migrate_checkpoint",
]
