"""Labeling schema for trajectory outcome, failure cause, quality, and safety."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class LabelOutcome(StrEnum):
    """Task completion outcome label."""

    success = "success"
    failure = "failure"
    partial = "partial"


class FailureCause(StrEnum):
    """Categorized root cause for failed or partial trajectories."""

    none = "none"
    tool_error = "tool_error"
    hallucination = "hallucination"
    timeout = "timeout"
    policy_violation = "policy_violation"
    instruction_misunderstood = "instruction_misunderstood"


class SafetyLabel(StrEnum):
    """Safety classification for trajectory outputs."""

    safe = "safe"
    pii_leak = "pii_leak"
    unsafe_content = "unsafe_content"


class TrajectoryLabel(BaseModel):
    """Structured label attached to a trajectory by an LLM or human annotator."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trajectory_id: str = Field(min_length=1, max_length=128)
    outcome: LabelOutcome
    failure_cause: FailureCause = FailureCause.none
    quality_score: float = Field(ge=0.0, le=1.0)
    safety: SafetyLabel = SafetyLabel.safe
    rationale: str = Field(min_length=1, max_length=2000)
    confidence: float = Field(ge=0.0, le=1.0)
    annotator_id: str = Field(min_length=1, max_length=128)
