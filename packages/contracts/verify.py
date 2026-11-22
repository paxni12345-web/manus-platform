"""Verification contracts for E30 blind verifier, criteria, and repair loops.

Callers: Blind verifier, builtin checkers, DB repo/router, web UI, unit tests.
Constraints: Pure Pydantic v2 data models + Enums; zero agent_core or DB imports.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import (
    JsonDict,
    Money,
    UtcDateTime,
    new_ulid,
    utc_now,
)


class CriteriaEditor(StrEnum):
    """Author or last editor of an acceptance criterion."""

    agent = "agent"
    user = "user"


class CheckOutcome(StrEnum):
    """Three-state verification outcome; uncertain never masquerades as pass."""

    pass_ = "pass"  # noqa: S105
    fail = "fail"
    uncertain = "uncertain"


class CheckerRisk(StrEnum):
    """Risk classification governing verification order and budget allocation."""

    low = "low"
    medium = "medium"
    high = "high"


class DisagreementAction(StrEnum):
    """Explicit resolution strategy when multi-judge panel results conflict."""

    request_evidence = "request_evidence"
    add_judge = "add_judge"
    ask_user = "ask_user"


class EvidenceRef(BaseModel):
    """Pointer to sanitized artifact, file slice, tool output, or citation snippet."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    kind: str = Field(min_length=1, max_length=64)
    path: str = Field(default="", max_length=1024)
    sha256: str = Field(default="", max_length=128)
    snippet: str = Field(default="", max_length=8000)
    source_url: str | None = Field(default=None, max_length=2048)
    byte_size: int = Field(default=0, ge=0)
    truncated: bool = False


class CriteriaItem(BaseModel):
    """Single verifiable acceptance criterion bound to a checker and optional lock."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=2000)
    checker: str = Field(min_length=1, max_length=128)
    required: bool = True
    weight: float = Field(default=1.0, ge=0.0, le=100.0)
    params: JsonDict = Field(default_factory=dict)
    edited_by: CriteriaEditor = CriteriaEditor.agent
    locked: bool = False


class AcceptanceCriteria(BaseModel):
    """Versioned set of acceptance criteria attached to a task run."""

    model_config = ConfigDict(frozen=True)

    task_id: str = Field(min_length=1, max_length=128)
    version: int = Field(default=1, ge=1)
    items: list[CriteriaItem] = Field(default_factory=list)
    updated_by: CriteriaEditor = CriteriaEditor.agent
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class CheckResult(BaseModel):
    """Outcome produced by a deterministic checker or blind judge on one criterion."""

    model_config = ConfigDict(frozen=True)

    criterion_id: str = Field(min_length=1, max_length=128)
    checker: str = Field(min_length=1, max_length=128)
    outcome: CheckOutcome
    reason: str = Field(min_length=1, max_length=4000)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=512)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    cost_usd: Money = Decimal("0")
    elapsed_ms: int = Field(default=0, ge=0)


class Verdict(BaseModel):
    """Aggregated verification verdict across all evaluated criteria items."""

    model_config = ConfigDict(frozen=True)

    overall: CheckOutcome
    per_item: list[CheckResult] = Field(default_factory=list)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    suggested_fixes: list[str] = Field(default_factory=list)
    summary: str = Field(default="", max_length=4000)


class RepairRound(BaseModel):
    """Single bounded repair iteration targeting previously failed criteria IDs."""

    model_config = ConfigDict(frozen=True)

    round_number: int = Field(ge=1, le=2)
    failed_criteria_ids: list[str] = Field(default_factory=list)
    fixes_applied: list[str] = Field(default_factory=list)
    rechecked_ids: list[str] = Field(default_factory=list)
    verdict: Verdict
    cost_usd: Money = Decimal("0")


class VerificationRun(BaseModel):
    """Complete verification record persisted for audit, UI display, and calibration."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    task_id: str = Field(min_length=1, max_length=128)
    criteria: AcceptanceCriteria
    verdict: Verdict
    rounds: list[RepairRound] = Field(default_factory=list)
    total_cost_usd: Money = Decimal("0")
    created_at: UtcDateTime = Field(default_factory=utc_now)


__all__ = [
    "AcceptanceCriteria",
    "CheckOutcome",
    "CheckResult",
    "CheckerRisk",
    "CriteriaEditor",
    "CriteriaItem",
    "DisagreementAction",
    "EvidenceRef",
    "RepairRound",
    "Verdict",
    "VerificationRun",
]
