"""Ext2 multi-agent team, role, delegation, message, and blackboard contracts.

Callers: packages/agent_core/multi, roles, db agent_run_repo, API team router, tests.
Constraints: Contracts layer only (stdlib/pydantic/contracts.common); <= 300 LOC.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now


class TrustTier(StrEnum):
    """Trust tier assigned to a spawned subagent role."""

    trusted = "trusted"
    restricted = "restricted"
    untrusted = "untrusted"


class AgentRunStatus(StrEnum):
    """Lifecycle status for a single agent node in a multi-agent DAG run."""

    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class AgentMessageKind(StrEnum):
    """Typed message envelopes exchanged over the team message bus."""

    request = "request"
    result = "result"
    question = "question"
    critique = "critique"


class RoleSpec(BaseModel):
    """Registered subagent role definition and least-privilege tool allowlist."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=128)
    prompt: str = Field(min_length=4, max_length=8000)
    allowed_tools: list[str] = Field(default_factory=list, max_length=64)
    budget_cap_usd: Money = Field(default=Decimal("0.500000"), ge=Decimal("0"))
    recommended_model: str = Field(default="gemini-4-hydrogen-medium", max_length=128)
    trust_tier: TrustTier = TrustTier.restricted
    can_write_blackboard: bool = False


class DelegationContract(BaseModel):
    """Explicit input/output/budget/timeout contract between caller and subagent."""

    model_config = ConfigDict(extra="forbid")

    contract_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    caller_agent_id: str = Field(min_length=2, max_length=64)
    role: str = Field(min_length=2, max_length=64)
    objective: str = Field(min_length=3, max_length=2000)
    input_data: dict[str, Any] = Field(default_factory=dict)
    required_output_keys: list[str] = Field(default_factory=list, max_length=32)
    success_criteria: list[str] = Field(default_factory=list, max_length=32)
    allowed_tools: list[str] = Field(default_factory=list, max_length=64)
    budget_usd: Money = Field(default=Decimal("0.250000"), ge=Decimal("0"))
    timeout_seconds: int = Field(default=120, ge=5, le=3600)


class TeamSpec(BaseModel):
    """Team composition, DAG edges, and total budget envelope for a task."""

    model_config = ConfigDict(extra="forbid")

    team_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    task_id: str = Field(min_length=2, max_length=64)
    goal: str = Field(min_length=3, max_length=2000)
    rationale: str = Field(min_length=3, max_length=500)
    roles: list[str] = Field(default_factory=list, min_length=1, max_length=32)
    dependencies: dict[str, list[str]] = Field(default_factory=dict)
    total_budget_usd: Money = Field(default=Decimal("2.000000"), ge=Decimal("0"))
    max_depth: int = Field(default=2, ge=1, le=5)
    max_width: int = Field(default=5, ge=1, le=20)
    max_total_agents: int = Field(default=12, ge=1, le=50)


class AgentMessage(BaseModel):
    """Structured message passed between agents in a team run."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    team_id: str = Field(min_length=2, max_length=64)
    sender_id: str = Field(min_length=2, max_length=64)
    recipient_id: str = Field(min_length=2, max_length=64)
    kind: AgentMessageKind
    content: str = Field(default="", max_length=16_384)
    artifact_ref: str | None = Field(default=None, max_length=256)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class BlackboardEntry(BaseModel):
    """Versioned shared knowledge entry stored on a team blackboard."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=128)
    value: Any
    version: int = Field(default=1, ge=1)
    author_agent_id: str = Field(min_length=2, max_length=64)
    author_role: str = Field(min_length=2, max_length=64)
    category: str = Field(
        default="fact",
        pattern=r"^(fact|file|conclusion|conflict)$",
    )
    updated_at: UtcDateTime = Field(default_factory=utc_now)


AgentRoleSpec = RoleSpec

__all__ = [
    "AgentMessage",
    "AgentMessageKind",
    "AgentRoleSpec",
    "AgentRunStatus",
    "BlackboardEntry",
    "DelegationContract",
    "RoleSpec",
    "TeamSpec",
    "TrustTier",
]
