"""Unit tests for UsageRecord, QuotaState, and exact Decimal CostBreakdown sums.

Target: packages/contracts/usage.py.
Constraints: Rejects float costs and validates exact Decimal summation per model/tool.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id, new_user_id
from packages.contracts.usage import CostBreakdown, QuotaState, UsageKind, UsageRecord


def test_cost_breakdown_from_records_sums_decimals_accurately() -> None:
    """CostBreakdown.from_records computes exact Decimal totals across models/tools."""
    uid = new_user_id()
    tid = new_task_id()
    records = [
        UsageRecord(
            user_id=uid,
            task_id=tid,
            kind=UsageKind.llm,
            model="claude-sonnet-4-6",
            tokens_in=1000,
            tokens_out=250,
            cost_usd=Decimal("0.10"),
        ),
        UsageRecord(
            user_id=uid,
            task_id=tid,
            kind=UsageKind.llm,
            model="claude-sonnet-4-6",
            tokens_in=500,
            tokens_out=100,
            cost_usd=Decimal("0.20"),
        ),
        UsageRecord(
            user_id=uid,
            task_id=tid,
            kind=UsageKind.tool,
            tool="web_search",
            cost_usd=Decimal("0.005000"),
        ),
    ]
    breakdown = CostBreakdown.from_records(records)
    assert breakdown.total_usd == Decimal("0.305000")
    assert breakdown.per_model["claude-sonnet-4-6"] == Decimal("0.30")
    assert breakdown.per_tool["web_search"] == Decimal("0.005000")
    assert breakdown.total_tokens_in == 1500
    assert breakdown.total_tokens_out == 350


def test_quota_state_properties_and_float_rejection() -> None:
    """QuotaState tracks remaining budget and concurrency caps cleanly."""
    uid = new_user_id()
    quota = QuotaState(
        user_id=uid,
        monthly_limit_usd=Decimal("10.00"),
        monthly_used_usd=Decimal("7.25"),
        max_concurrent_tasks=3,
        active_tasks=3,
    )
    assert quota.remaining_usd == Decimal("2.75")
    assert quota.is_budget_exceeded is False
    assert quota.is_concurrency_exceeded is True

    with pytest.raises(ValidationError):
        UsageRecord(
            user_id=uid,
            task_id=new_task_id(),
            cost_usd=0.05,  # type: ignore[arg-type]
        )
