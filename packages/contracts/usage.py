"""Usage metering records, tenant quota state, and exact Decimal cost breakdowns.

Callers: UsageSink, LLM usage recorder, observability cost_tracker, and /v1/usage API.
Constraints: All USD cost fields use Decimal Money without float arithmetic.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

from packages.contracts.common import Money, TaskId, UserId, UtcDateTime


class UsageKind(StrEnum):
    """Category of metered resource consumption."""

    llm = "llm"
    tool = "tool"
    sandbox = "sandbox"


class UsageRecord(BaseModel):
    """Append-only metered usage entry for a single task operation."""

    id: str | None = None
    user_id: UserId
    task_id: TaskId
    kind: UsageKind = UsageKind.llm
    model: str | None = None
    tool: str | None = None
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cache_read_tokens: int = Field(default=0, ge=0)
    cache_write_tokens: int = Field(default=0, ge=0)
    cost_usd: Money = Decimal(0)
    created_at: UtcDateTime | None = None


class QuotaState(BaseModel):
    """Current monthly budget and concurrency quota status for a user."""

    user_id: UserId
    plan_name: str = Field(default="free", min_length=1)
    monthly_limit_usd: Money
    monthly_used_usd: Money = Decimal(0)
    max_concurrent_tasks: int = Field(default=3, ge=1)
    active_tasks: int = Field(default=0, ge=0)

    @property
    def remaining_usd(self) -> Decimal:
        """Return non-negative remaining monthly USD allowance."""
        return max(Decimal(0), self.monthly_limit_usd - self.monthly_used_usd)

    @property
    def is_budget_exceeded(self) -> bool:
        """Return True when monthly spend has reached or exceeded the limit."""
        return self.monthly_used_usd >= self.monthly_limit_usd

    @property
    def is_concurrency_exceeded(self) -> bool:
        """Return True when active tasks reach or exceed max_concurrent_tasks."""
        return self.active_tasks >= self.max_concurrent_tasks


class CostBreakdown(BaseModel):
    """Aggregated USD spend grouped by model and tool with exact Decimal sums."""

    total_usd: Money = Decimal(0)
    per_model: dict[str, Money] = Field(default_factory=dict)
    per_tool: dict[str, Money] = Field(default_factory=dict)
    total_tokens_in: int = Field(default=0, ge=0)
    total_tokens_out: int = Field(default=0, ge=0)

    @classmethod
    def from_records(cls, records: Sequence[UsageRecord]) -> CostBreakdown:
        """Aggregate a sequence of UsageRecord entries using exact Decimal summation."""
        total = Decimal(0)
        per_model: dict[str, Decimal] = {}
        per_tool: dict[str, Decimal] = {}
        tokens_in = 0
        tokens_out = 0

        for record in records:
            total += record.cost_usd
            tokens_in += record.tokens_in
            tokens_out += record.tokens_out
            if record.model:
                per_model[record.model] = (
                    per_model.get(record.model, Decimal(0)) + record.cost_usd
                )
            if record.tool:
                per_tool[record.tool] = (
                    per_tool.get(record.tool, Decimal(0)) + record.cost_usd
                )

        return cls(
            total_usd=total,
            per_model=per_model,
            per_tool=per_tool,
            total_tokens_in=tokens_in,
            total_tokens_out=tokens_out,
        )


__all__ = ["CostBreakdown", "QuotaState", "UsageKind", "UsageRecord"]
