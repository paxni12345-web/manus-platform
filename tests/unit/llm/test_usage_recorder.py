"""Unit tests for packages/llm/usage_recorder.py."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.common import TaskId, UserId
from packages.contracts.llm import LLMResponse, StopReason, TextBlock, Usage
from packages.contracts.usage import UsageKind, UsageRecord
from packages.llm.usage_recorder import UsageRecorder
from packages.observability.cost_tracker import BudgetExceededError, CostTracker


class _InMemoryUsageSink:
    def __init__(self) -> None:
        self.records: list[UsageRecord] = []

    async def record_usage(self, record: UsageRecord) -> None:
        self.records.append(record)


@pytest.mark.unit
async def test_usage_recorder_persists_to_sink_and_cost_tracker() -> None:
    """Records exact Decimal USD spend to UsageSink, CostTracker, and history."""
    sink = _InMemoryUsageSink()
    tracker = CostTracker(default_limit_usd=Decimal("5.00"))
    recorder = UsageRecorder(usage_sink=sink, cost_tracker=tracker, emit_metrics=False)

    rec = await recorder.record(
        task_id="tsk_01",
        user_id="usr_01",
        model="claude-sonnet-4-6",
        usage=Usage(tokens_in=100_000, tokens_out=20_000),
    )

    # claude-sonnet-4-6: 100k*3/1M + 20k*15/1M = 0.30 + 0.30 = 0.600000
    assert rec.kind == UsageKind.llm
    assert rec.task_id == TaskId("tsk_01")
    assert rec.user_id == UserId("usr_01")
    assert rec.cost_usd == Decimal("0.600000")
    assert len(sink.records) == 1
    assert sink.records[0] == rec
    assert len(recorder.history) == 1
    assert tracker.get_spent("tsk_01") == Decimal("0.600000")


@pytest.mark.unit
async def test_usage_recorder_raises_budget_exceeded_when_limit_crossed() -> None:
    """Raises BudgetExceededError when raise_on_exceeded=True and task hits limit."""
    sink = _InMemoryUsageSink()
    tracker = CostTracker()
    tracker.register_task("tsk_tight", max_usd=Decimal("0.05"))
    recorder = UsageRecorder(usage_sink=sink, cost_tracker=tracker, emit_metrics=False)

    response = LLMResponse(
        content=[TextBlock(text="done")],
        stop_reason=StopReason.end_turn,
        usage=Usage(tokens_in=50_000, tokens_out=10_000),
        model="claude-sonnet-4-6",
    )

    with pytest.raises(BudgetExceededError) as exc_info:
        await recorder.record_response(
            task_id="tsk_tight",
            user_id="usr_01",
            response=response,
            raise_on_exceeded=True,
        )

    assert exc_info.value.task_id == "tsk_tight"
    assert exc_info.value.spent_usd >= Decimal("0.05")
    assert len(recorder.history) == 1
    # BudgetExceededError raises from CostTracker before UsageSink if tracker trips;
    # history retains the call record.
    assert len(sink.records) == 0


@pytest.mark.unit
async def test_usage_recorder_respects_explicit_cost_override() -> None:
    """Explicit cost_usd overrides catalog lookup even for custom model names."""
    recorder = UsageRecorder(emit_metrics=False)
    rec = await recorder.record(
        task_id="tsk_custom",
        user_id="usr_01",
        model="custom-local-model",
        usage=Usage(tokens_in=500, tokens_out=100),
        cost_usd=Decimal("0.001250"),
    )

    assert rec.cost_usd == Decimal("0.001250")
    assert rec.model == "custom-local-model"
