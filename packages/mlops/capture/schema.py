"""Lightweight trajectory schema referencing external storage objects."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.common import UtcDateTime, new_ulid, utc_now
from packages.contracts.mlops import ConsentScope

_MAX_INLINE_REF_LEN = 512


class TrajectoryOutcome(StrEnum):
    """Terminal outcome of a captured agent task."""

    success = "success"
    failure = "failure"
    cancelled = "cancelled"
    timeout = "timeout"
    unknown = "unknown"


class Step(BaseModel):
    """Single agent/user/tool step storing content via storage references only."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    role: str = Field(min_length=1, max_length=32)
    content_ref: str = Field(min_length=1, max_length=_MAX_INLINE_REF_LEN)
    tool_calls: tuple[str, ...] = ()
    observations_ref: str | None = Field(default=None, max_length=_MAX_INLINE_REF_LEN)
    cost: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))

    @field_validator("content_ref", "observations_ref")
    @classmethod
    def _must_be_storage_ref(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "://" not in value and not value.startswith("obj/"):
            raise ValueError("Content must be a storage reference URI or obj/ key")
        return value


class Trajectory(BaseModel):
    """Captured task trajectory with consent scope, labels, and step references."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    task_id: str = Field(min_length=1, max_length=128)
    owner_hash: str = Field(min_length=16, max_length=128)
    region: str = Field(min_length=2, max_length=32)
    steps: tuple[Step, ...] = ()
    outcome: TrajectoryOutcome = TrajectoryOutcome.unknown
    labels: dict[str, str] = Field(default_factory=dict)
    consent_scope: ConsentScope
    created_at: UtcDateTime = Field(default_factory=utc_now)

    @field_validator("consent_scope")
    @classmethod
    def _reject_unconsented(cls, value: ConsentScope) -> ConsentScope:
        if value == ConsentScope.none:
            raise ValueError("Cannot instantiate Trajectory with ConsentScope.none")
        return value

    def to_payload(self) -> dict[str, Any]:
        """Serialize trajectory to a JSON-safe dictionary."""
        return self.model_dump(mode="json")

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> Trajectory:
        """Deserialize trajectory from a JSON dictionary."""
        return cls.model_validate(payload)
