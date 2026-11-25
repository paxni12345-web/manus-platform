"""Ext2 self-learning proposal, consent, and failure mode taxonomy contracts.

Callers: packages/agent_core/learning/ext2, db learning_repo, API learning, worker.
Constraints: Default consent disabled; explicit user approval required; <= 300 LOC.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, new_ulid, utc_now


class LearningProposalKind(StrEnum):
    """Artifact kinds proposed by the offline learning pipeline."""

    skill = "skill"
    playbook = "playbook"
    lesson = "lesson"
    macro = "macro"


class LearningProposalStatus(StrEnum):
    """Review and lifecycle statuses for a learning proposal."""

    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    edited = "edited"
    active_user = "active_user"
    active_team = "active_team"
    active_global = "active_global"
    decayed = "decayed"
    forgotten = "forgotten"


class LearningConsent(BaseModel):
    """Per-user or per-org learning policy; disabled by default."""

    model_config = ConfigDict(extra="forbid")

    owner_id: str = Field(min_length=2, max_length=64)
    org_id: str | None = Field(default=None, max_length=64)
    enabled: bool = False
    allow_skills: bool = False
    allow_playbooks: bool = False
    allow_lessons: bool = False
    allow_macros: bool = False
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class LearningProposal(BaseModel):
    """User-reviewable learning candidate distilled from verified runs."""

    model_config = ConfigDict(extra="forbid")

    proposal_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    owner_id: str = Field(min_length=2, max_length=64)
    kind: LearningProposalKind
    title: str = Field(min_length=2, max_length=160)
    body_ref: str = Field(min_length=2, max_length=256)
    source_runs: list[str] = Field(default_factory=list, max_length=64)
    status: LearningProposalStatus = LearningProposalStatus.pending
    eval_delta: float = Field(default=0.0, ge=-1.0, le=1.0)
    summary: str = Field(default="", max_length=1000)
    created_at: UtcDateTime = Field(default_factory=utc_now)
    decided_at: UtcDateTime | None = None


class FailureCategory(StrEnum):
    """Canonical failure taxonomy categories for run post-mortems."""

    element_not_found = "element_not_found"
    loop_same_action = "loop_same_action"
    misinterpreted_goal = "misinterpreted_goal"
    wrong_tool_selected = "wrong_tool_selected"
    insufficient_info = "insufficient_info"
    schema_validation = "schema_validation"
    timeout_exceeded = "timeout_exceeded"
    permission_denied = "permission_denied"
    network_transient = "network_transient"
    budget_exhausted = "budget_exhausted"


class FailureModeRecord(BaseModel):
    """Classified failure observation extracted from an execution trace."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=4, max_length=64)
    category: FailureCategory
    confidence: float = Field(ge=0.0, le=1.0)
    lesson_hint: str = Field(min_length=4, max_length=500)


__all__ = [
    "FailureCategory",
    "FailureModeRecord",
    "LearningConsent",
    "LearningProposal",
    "LearningProposalKind",
    "LearningProposalStatus",
]
