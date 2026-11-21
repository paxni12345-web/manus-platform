"""Tool specifications, execution results, and Dependency-Inversion Protocol ports.

Callers: All tool modules, agent_core dispatcher/runtime, security audit, and llm usage.
Constraints: Protocol ports live here (ADR-002) so tools never import agent_core or db.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field, field_validator, model_validator

from packages.contracts.common import ApprovalId, JsonDict, Money, TaskId, UtcDateTime
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.plan import Plan, TodoItem
from packages.contracts.usage import UsageRecord


class RiskLevel(StrEnum):
    """Risk classification governing approval gates for tool execution."""

    low = "low"
    medium = "medium"
    high = "high"


class ToolSpec(BaseModel):
    """Declarative metadata and JSON Schema exposed to the LLM for a tool."""

    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    json_schema: JsonDict
    risk: RiskLevel = RiskLevel.low
    timeout_s: int = Field(default=60, gt=0)
    read_only: bool = False
    connector_id: str | None = None
    required_scopes: list[str] = Field(default_factory=list)


class ToolError(BaseModel):
    """Structured error returned when a tool execution fails."""

    code: ErrorCode
    message: str = Field(min_length=1)
    hint: str | None = None
    retryable: bool = False


class PauseSignal(BaseModel):
    """Signal emitted by interactive tools to pause execution until user input."""

    reason: Literal[
        "ask_user", "approval_required", "takeover_required", "connector_auth"
    ]
    question: str | None = None
    options: list[str] = Field(default_factory=list)
    allow_free_text: bool = True
    approval_id: ApprovalId | None = None
    action: str | None = None
    risk: RiskLevel | None = None
    expires_at: UtcDateTime | None = None


class ToolResult(BaseModel):
    """Canonical result envelope returned by every tool implementation."""

    ok: bool
    output: str | JsonDict = ""
    error: ToolError | None = None
    artifacts: list[FileRef] = Field(default_factory=list)
    pause_signal: PauseSignal | None = None

    @model_validator(mode="after")
    def _validate_error_on_failure(self) -> ToolResult:
        if not self.ok and self.error is None:
            raise ValueError("ToolResult with ok=False must include a ToolError")
        return self


class SubagentOutcome(BaseModel):
    """Summary and artifacts returned when a spawned subagent completes."""

    subagent_id: str | None = None
    role: str = Field(min_length=1)
    ok: bool = True
    summary: str
    artifacts: list[FileRef] = Field(default_factory=list)
    steps_used: int = Field(default=0, ge=0)
    cost_usd: Money = Decimal(0)


class DeliverableSpec(BaseModel):
    """Declared deliverable entry passed to FinishPort for verification."""

    path: str = Field(min_length=1)
    description: str = Field(min_length=1)

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


class FinishValidation(BaseModel):
    """Verification outcome checking that declared deliverables exist and are valid."""

    ok: bool
    deliverables: list[FileRef] = Field(default_factory=list)
    missing_paths: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


@runtime_checkable
class EventEmitterPort(Protocol):
    """Dependency-inversion port allowing tools to emit task events."""

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        """Emit a typed event for the given task."""


@runtime_checkable
class PlanPort(Protocol):
    """Dependency-inversion port allowing todo_update to persist task plans."""

    async def update_plan(self, task_id: TaskId, items: list[TodoItem]) -> Plan:
        """Validate and persist updated todo items, returning the saved Plan."""


@runtime_checkable
class SubagentPort(Protocol):
    """Dependency-inversion port allowing spawn_subagent to delegate subtasks."""

    async def spawn(
        self,
        role: str,
        instruction: str,
        tools: list[str] | None,
        max_steps: int | None,
    ) -> SubagentOutcome:
        """Spawn a bounded subagent and await its outcome."""


@runtime_checkable
class FinishPort(Protocol):
    """Dependency-inversion port allowing finish tool to verify deliverables."""

    async def validate_and_finalize(
        self,
        task_id: TaskId,
        summary: str,
        deliverables: list[DeliverableSpec],
        assumptions: list[str],
    ) -> FinishValidation:
        """Validate all deliverable paths exist and finalize task output."""


@runtime_checkable
class AuditSink(Protocol):
    """Dependency-inversion port decoupling security audit helpers from db."""

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: JsonDict,
        ip: str | None,
    ) -> None:
        """Append an immutable audit log record."""


@runtime_checkable
class UsageSink(Protocol):
    """Dependency-inversion port decoupling LLM usage recording from db."""

    async def record_usage(self, record: UsageRecord) -> None:
        """Persist a metered usage record."""


__all__ = [
    "AuditSink",
    "DeliverableSpec",
    "EventEmitterPort",
    "FinishPort",
    "FinishValidation",
    "PauseSignal",
    "PlanPort",
    "RiskLevel",
    "SubagentOutcome",
    "SubagentPort",
    "ToolError",
    "ToolResult",
    "ToolSpec",
    "UsageSink",
]
