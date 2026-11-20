"""LLM token/USD usage recording to UsageSink port, CostTracker, and metrics.

Callers: packages/llm/client.py and unit/integration usage tests.
Constraints: Uses UsageSink port (never imports packages.db); Decimal USD only.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from packages.contracts.common import TaskId, UserId
from packages.contracts.llm import LLMResponse, Usage
from packages.contracts.tool import UsageSink
from packages.contracts.usage import UsageKind, UsageRecord
from packages.llm.cost_calculator import CostCalculator
from packages.observability.cost_tracker import CostTracker
from packages.observability.metrics import record_llm_cost, record_llm_tokens


class UsageRecorder:
    """Records per-call LLM token usage and exact Decimal USD spend."""

    def __init__(
        self,
        *,
        usage_sink: UsageSink | None = None,
        cost_tracker: CostTracker | None = None,
        cost_calculator: CostCalculator | None = None,
        strict_catalog: bool = False,
        emit_metrics: bool = True,
    ) -> None:
        self._sink = usage_sink
        self._tracker = cost_tracker
        self._calculator = cost_calculator or CostCalculator()
        self._strict_catalog = strict_catalog
        self._emit_metrics = emit_metrics
        self._history: list[UsageRecord] = []

    @property
    def cost_tracker(self) -> CostTracker | None:
        """Return the attached CostTracker if configured."""
        return self._tracker

    @property
    def history(self) -> list[UsageRecord]:
        """Return recorded UsageRecord entries captured in memory."""
        return list(self._history)

    async def record(
        self,
        *,
        task_id: str,
        user_id: str,
        model: str,
        usage: Usage,
        cost_usd: Decimal | None = None,
        raise_on_exceeded: bool = False,
    ) -> UsageRecord:
        """Compute cost, update CostTracker + metrics, and forward to UsageSink."""
        resolved_cost = (
            cost_usd
            if cost_usd is not None
            else self._calculator.calculate_cost(
                model, usage, allow_unknown=not self._strict_catalog
            )
        )
        record = UsageRecord(
            user_id=UserId(user_id),
            task_id=TaskId(task_id),
            kind=UsageKind.llm,
            model=model,
            tokens_in=usage.tokens_in,
            tokens_out=usage.tokens_out,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
            cost_usd=resolved_cost,
            created_at=datetime.now(UTC),
        )
        self._history.append(record)

        if self._emit_metrics:
            for kind, count in (
                ("input", usage.tokens_in),
                ("output", usage.tokens_out),
                ("cache_read", usage.cache_read_tokens),
                ("cache_write", usage.cache_write_tokens),
            ):
                if count > 0:
                    record_llm_tokens(model, kind, count)
            if resolved_cost > Decimal("0"):
                record_llm_cost(resolved_cost)

        if self._tracker is not None:
            self._tracker.record_usage(record, raise_on_exceeded=raise_on_exceeded)

        if self._sink is not None:
            await self._sink.record_usage(record)

        return record

    async def record_response(
        self,
        *,
        task_id: str,
        user_id: str,
        response: LLMResponse,
        raise_on_exceeded: bool = False,
    ) -> UsageRecord:
        """Convenience wrapper extracting model and usage directly from LLMResponse."""
        return await self.record(
            task_id=task_id,
            user_id=user_id,
            model=response.model,
            usage=response.usage,
            raise_on_exceeded=raise_on_exceeded,
        )


__all__ = ["UsageRecorder"]
