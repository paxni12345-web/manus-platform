"""Thread-safe exact Decimal per-task Cost Guard tracker and threshold alerts.

Callers: packages/observability/__init__.py, LLM runtime, and Cost Guard hooks.
Constraints: Imports contracts/stdlib only (no floats or DB deps); < 250 LOC.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Final, Literal

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.usage import UsageRecord

DEFAULT_MAX_USD: Final[Decimal] = Decimal("1.00")
BUDGET_THRESHOLDS: Final[tuple[Literal[80, 95], ...]] = (80, 95)


def _to_decimal(value: Decimal | int | str) -> Decimal:
    if isinstance(value, bool | float):
        raise TypeError(
            "Monetary amounts must be Decimal, int, or str (never float/bool)"
        )
    amount = value if isinstance(value, Decimal) else Decimal(str(value))
    if not amount.is_finite() or amount < Decimal("0"):
        raise ValueError(
            f"Monetary amount must be finite and non-negative, got {amount}"
        )
    return amount


class BudgetExceededError(AppError):
    """Raised when accumulated task spend reaches or exceeds the task USD limit."""

    def __init__(self, task_id: str, spent_usd: Decimal, limit_usd: Decimal) -> None:
        super().__init__(
            ErrorCode.QUOTA_EXCEEDED,
            f"Task {task_id} exceeded budget (${spent_usd} >= ${limit_usd})",
            details={
                "task_id": task_id,
                "spent_usd": str(spent_usd),
                "limit_usd": str(limit_usd),
            },
            hint="Increase task budget or finalize deliverables",
            retryable=False,
            http_status=402,
        )
        self.task_id = task_id
        self.spent_usd = spent_usd
        self.limit_usd = limit_usd


@dataclass(frozen=True, slots=True)
class BudgetThresholdEvent:
    """One-shot warning payload emitted at 80% and 95% budget utilization."""

    task_id: str
    pct: Literal[80, 95]
    spent_usd: Decimal
    limit_usd: Decimal


@dataclass(frozen=True, slots=True)
class CostStatus:
    """Snapshot of a task's current spend, budget limit, and triggered alerts."""

    task_id: str
    spent_usd: Decimal
    limit_usd: Decimal
    remaining_usd: Decimal
    pct_used: Decimal
    exceeded: bool
    warnings_emitted: tuple[int, ...]
    record_count: int


WarningCallback = Callable[[BudgetThresholdEvent], None]


@dataclass(slots=True)
class _TaskState:
    limit_usd: Decimal
    spent_usd: Decimal = Decimal("0")
    emitted: set[int] = field(default_factory=set)
    callback: WarningCallback | None = None
    record_count: int = 0


def _build_status(task_id: str, st: _TaskState) -> CostStatus:
    remaining = max(Decimal("0"), st.limit_usd - st.spent_usd)
    pct = (
        Decimal("100")
        if st.limit_usd == Decimal("0")
        else (st.spent_usd * Decimal("100")) / st.limit_usd
    )
    return CostStatus(
        task_id=task_id,
        spent_usd=st.spent_usd,
        limit_usd=st.limit_usd,
        remaining_usd=remaining,
        pct_used=pct,
        exceeded=st.spent_usd >= st.limit_usd,
        warnings_emitted=tuple(sorted(st.emitted)),
        record_count=st.record_count,
    )


class CostTracker:
    """Thread-safe exact-Decimal per-task spend tracker enforcing Cost Guard rules."""

    def __init__(
        self, default_limit_usd: Decimal | int | str = DEFAULT_MAX_USD
    ) -> None:
        self._default_limit = _to_decimal(default_limit_usd)
        self._lock = threading.Lock()
        self._tasks: dict[str, _TaskState] = {}

    def register_task(
        self,
        task_id: str,
        max_usd: Decimal | int | str | None = None,
        *,
        warning_callback: WarningCallback | None = None,
    ) -> CostStatus:
        """Register or update budget limit and warning callback for `task_id`."""
        limit = self._default_limit if max_usd is None else _to_decimal(max_usd)
        with self._lock:
            state = self._tasks.get(task_id)
            if state is None:
                state = _TaskState(limit_usd=limit, callback=warning_callback)
                self._tasks[task_id] = state
            else:
                state.limit_usd = limit
                if warning_callback is not None:
                    state.callback = warning_callback
            return _build_status(task_id, state)

    def record_cost(
        self,
        task_id: str,
        amount_usd: Decimal | int | str,
        *,
        raise_on_exceeded: bool = False,
    ) -> CostStatus:
        """Add `amount_usd` to `task_id` and fire 80%/95% warnings once each."""
        delta = _to_decimal(amount_usd)
        to_emit: list[tuple[WarningCallback, BudgetThresholdEvent]] = []
        with self._lock:
            state = self._tasks.get(task_id)
            if state is None:
                state = _TaskState(limit_usd=self._default_limit)
                self._tasks[task_id] = state
            state.spent_usd += delta
            state.record_count += 1
            status = _build_status(task_id, state)
            if state.limit_usd > Decimal("0") and state.callback is not None:
                for threshold in BUDGET_THRESHOLDS:
                    if (
                        status.pct_used >= Decimal(threshold)
                        and threshold not in state.emitted
                    ):
                        state.emitted.add(threshold)
                        evt = BudgetThresholdEvent(
                            task_id=task_id,
                            pct=threshold,
                            spent_usd=state.spent_usd,
                            limit_usd=state.limit_usd,
                        )
                        to_emit.append((state.callback, evt))
            status = _build_status(task_id, state)
        for cb, evt in to_emit:
            cb(evt)
        if raise_on_exceeded and status.exceeded:
            raise BudgetExceededError(task_id, status.spent_usd, status.limit_usd)
        return status

    def record_usage(
        self, record: UsageRecord, *, raise_on_exceeded: bool = False
    ) -> CostStatus:
        """Accumulate spend from a canonical `UsageRecord` contract."""
        return self.record_cost(
            record.task_id, record.cost_usd, raise_on_exceeded=raise_on_exceeded
        )

    def check_budget(self, task_id: str) -> CostStatus:
        """Return active `CostStatus` or raise `BudgetExceededError` at >= 100%."""
        status = self.get_status(task_id)
        if status.exceeded:
            raise BudgetExceededError(task_id, status.spent_usd, status.limit_usd)
        return status

    def is_exceeded(self, task_id: str) -> bool:
        """Return True if `task_id` has reached or exceeded 100% of its budget."""
        return self.get_status(task_id).exceeded

    def get_spent(self, task_id: str) -> Decimal:
        """Return cumulative exact Decimal USD spent for `task_id`."""
        with self._lock:
            state = self._tasks.get(task_id)
            return state.spent_usd if state else Decimal("0")

    def get_status(self, task_id: str) -> CostStatus:
        """Return immutable `CostStatus` snapshot for `task_id`."""
        with self._lock:
            state = self._tasks.get(task_id)
            if state is None:
                return CostStatus(
                    task_id=task_id,
                    spent_usd=Decimal("0"),
                    limit_usd=self._default_limit,
                    remaining_usd=self._default_limit,
                    pct_used=Decimal("0"),
                    exceeded=False,
                    warnings_emitted=(),
                    record_count=0,
                )
            return _build_status(task_id, state)

    def clear_task(self, task_id: str) -> None:
        """Remove tracked state for `task_id`."""
        with self._lock:
            self._tasks.pop(task_id, None)

    def reset(self) -> None:
        """Clear all tracked task budgets."""
        with self._lock:
            self._tasks.clear()


__all__ = (
    "BUDGET_THRESHOLDS",
    "BudgetExceededError",
    "BudgetThresholdEvent",
    "CostStatus",
    "CostTracker",
    "DEFAULT_MAX_USD",
    "WarningCallback",
)
