"""Contracts for E22 MLOps trajectory capture, datasets, training, and rollouts."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now

_FORBIDDEN_PII_KEYS = frozenset(
    {"email", "phone", "raw_text", "raw_content", "prompt_text", "citizen_id", "ssn"}
)


class _StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConsentScope(StrEnum):
    """Explicit training and analytics consent levels (opt-in required)."""

    none = "none"
    eval_only = "eval_only"
    training_redacted = "training_redacted"
    research_internal = "research_internal"


class TrainingMethod(StrEnum):
    """Supported post-training and distillation methods."""

    sft = "sft"
    dpo = "dpo"
    lora = "lora"
    distill = "distill"


class RolloutStage(StrEnum):
    """Progressive promotion stages for model and prompt rollouts."""

    shadow = "shadow"
    canary = "canary"
    production = "production"
    rolled_back = "rolled_back"


class TrajectoryRef(_StrictContract):
    """Redacted trajectory index referencing object storage without raw PII."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    task_id: str = Field(min_length=1, max_length=128)
    owner_hash: str = Field(min_length=16, max_length=128)
    region: str = Field(min_length=2, max_length=32)
    consent_scope: ConsentScope
    storage_key: str = Field(min_length=1, max_length=512)
    step_count: int = Field(default=0, ge=0)
    outcome: str = Field(default="unknown", min_length=1, max_length=32)
    redacted: bool = True
    created_at: UtcDateTime = Field(default_factory=utc_now)
    deleted_at: UtcDateTime | None = None

    @field_validator("consent_scope")
    @classmethod
    def _require_consent_for_training(cls, value: ConsentScope) -> ConsentScope:
        if value == ConsentScope.none:
            raise ValueError("Cannot capture trajectory without explicit consent.")
        return value


class DatasetSpec(_StrictContract):
    """Versioned dataset assembly recipe and governance metadata."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=32)
    recipe: dict[str, Any] = Field(default_factory=dict)
    card_key: str = Field(min_length=1, max_length=512)
    row_count: int = Field(default=0, ge=0)
    created_by: str = Field(min_length=1, max_length=128)

    @field_validator("recipe")
    @classmethod
    def _reject_pii_columns_in_recipe(cls, value: dict[str, Any]) -> dict[str, Any]:
        cols = value.get("columns", ())
        if isinstance(cols, (list, tuple, set)):
            bad = _FORBIDDEN_PII_KEYS.intersection({str(c).lower() for c in cols})
            if bad:
                raise ValueError(f"Forbidden raw PII columns in recipe: {sorted(bad)}")
        return value


class TrainingJobSpec(_StrictContract):
    """Fine-tuning or distillation job specification with hard budget cap."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    base_model: str = Field(min_length=1, max_length=160)
    dataset_version: str = Field(min_length=1, max_length=160)
    method: TrainingMethod
    hparams: dict[str, str | int | float | bool] = Field(default_factory=dict)
    budget_usd: Money = Field(gt=Decimal(0), le=Decimal("50000.00"))
    provider: str = Field(default="local_trl", min_length=1, max_length=64)


class ExperimentRun(_StrictContract):
    """Reproducible experiment run metadata with seed, commit, and metrics."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=160)
    params: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    artifacts: tuple[str, ...] = ()
    seed: int = Field(ge=0)
    commit_sha: str = Field(min_length=7, max_length=64)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class RolloutConfig(_StrictContract):
    """Progressive promotion configuration and automated rollback guardrails."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    subject_type: str = Field(min_length=1, max_length=32)
    subject_ref: str = Field(min_length=1, max_length=160)
    stage: RolloutStage = RolloutStage.shadow
    traffic_pct: int = Field(default=0, ge=0, le=100)
    min_success_rate: float = Field(default=0.95, ge=0.0, le=1.0)
    max_error_rate: float = Field(default=0.05, ge=0.0, le=1.0)
    state: str = Field(default="active", min_length=1, max_length=32)


class PromptVersion(_StrictContract):
    """Versioned system or task prompt linked to evaluation evidence."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=32)
    body_ref: str = Field(min_length=1, max_length=512)
    eval_ref: str = Field(min_length=1, max_length=512)
    owner: str = Field(min_length=1, max_length=128)
    status: str = Field(default="draft", min_length=1, max_length=32)


__all__ = [
    "ConsentScope",
    "DatasetSpec",
    "ExperimentRun",
    "PromptVersion",
    "RolloutConfig",
    "RolloutStage",
    "TrainingJobSpec",
    "TrainingMethod",
    "TrajectoryRef",
]
