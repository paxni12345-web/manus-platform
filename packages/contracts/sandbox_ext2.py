"""Ext2 sandbox branching, time-travel snapshot, preview, and warm-pool contracts.

Callers: packages/sandbox/ext2, db repositories, API routers, worker, and tests.
Constraints: Contracts layer only (stdlib/pydantic/contracts.common).
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now


class BranchState(StrEnum):
    """Lifecycle states of a forked sandbox execution branch."""

    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    selected = "selected"
    discarded = "discarded"


class SnapshotRef(BaseModel):
    """Immutable reference to a layered copy-on-write sandbox snapshot."""

    model_config = ConfigDict(extra="forbid")

    snapshot_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    task_id: str = Field(min_length=2, max_length=64)
    step_seq: int = Field(ge=0)
    storage_key: str = Field(min_length=3, max_length=256)
    parent_snapshot_id: str | None = Field(default=None, max_length=64)
    size_bytes: int = Field(default=0, ge=0)
    file_count: int = Field(default=0, ge=0)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class BranchSpec(BaseModel):
    """Specification and budget allocation for one forked execution branch."""

    model_config = ConfigDict(extra="forbid")

    branch_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    task_id: str = Field(min_length=2, max_length=64)
    parent_id: str | None = Field(default=None, max_length=64)
    snapshot_id: str = Field(min_length=2, max_length=64)
    state: BranchState = BranchState.pending
    budget_usd: Money = Field(default=Decimal("0.500000"), ge=Decimal("0"))
    spent_usd: Money = Field(default=Decimal("0.000000"), ge=Decimal("0"))
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    max_steps: int = Field(default=25, ge=1, le=500)
    label: str = Field(default="", max_length=128)


class TimelineEntry(BaseModel):
    """Time-travel index mapping step sequence to snapshot and event IDs."""

    model_config = ConfigDict(extra="forbid")

    step_seq: int = Field(ge=0)
    event_id: str = Field(min_length=2, max_length=64)
    snapshot_id: str = Field(min_length=2, max_length=64)
    branch_id: str | None = Field(default=None, max_length=64)
    tool_name: str = Field(default="", max_length=128)
    label: str = Field(default="", max_length=256)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class PreviewSpec(BaseModel):
    """Authenticated temporary preview proxy specification for web outputs."""

    model_config = ConfigDict(extra="forbid")

    preview_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    task_id: str = Field(min_length=2, max_length=64)
    owner_id: str = Field(min_length=2, max_length=64)
    port: int = Field(ge=1024, le=65535)
    target_url: str = Field(min_length=7, max_length=512)
    token_hash: str = Field(min_length=16, max_length=128)
    expires_at: UtcDateTime
    sandbox_attr: str = Field(
        default="allow-scripts allow-forms",
        max_length=128,
    )


class PoolProfile(BaseModel):
    """Resource and residency profile for a warm sandbox pool."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=64)
    tier: str = Field(default="medium", pattern=r"^(small|medium|large|gpu)$")
    cpu_cores: float = Field(default=2.0, gt=0, le=64.0)
    memory_mb: int = Field(default=4096, ge=256, le=262144)
    disk_gb: int = Field(default=20, ge=1, le=1000)
    gpu_count: int = Field(default=0, ge=0, le=8)
    gpu_type: str | None = Field(default=None, max_length=64)
    image_variant: str = Field(default="python_data", max_length=64)
    warm_min: int = Field(default=1, ge=0, le=500)
    warm_max: int = Field(default=10, ge=1, le=2000)
    residency_region: str = Field(default="ap-southeast-1", max_length=64)


__all__ = [
    "BranchSpec",
    "BranchState",
    "PoolProfile",
    "PreviewSpec",
    "SnapshotRef",
    "TimelineEntry",
]
