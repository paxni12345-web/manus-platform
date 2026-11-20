"""Cost Guard budget tracker enforcing USD, step, and runtime wall-clock limits.

Callers: Agent loop, step_runner, subagent cost rollup, and runtime monitoring.
Constraints: Defaults $1.00 / 80 steps / 1800s; warns once at 80%/95%; stops at 100%.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from packages.config import limits as _lim
from packages.contracts.common import Money, TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.lifecycle import BudgetWarning
from packages.contracts.task import TaskBudget
from packages.contracts.tool import EventEmitterPort

_ERR_KEYS: set[str] = set(
    "spent_usd max_usd steps_used max_steps elapsed_seconds max_seconds".split()
)


class BudgetDimension(StrEnum):
    """Resource dimension tracked by the Cost Guard budget."""

    usd = "usd"
    steps = "steps"
    seconds = "seconds"


class BudgetRemaining(BaseModel):
    """Remaining USD, step count, and runtime seconds allowance."""

    model_config = ConfigDict(frozen=True)
    usd: Money
    steps: int
    seconds: int


class BudgetStatus(BaseModel):
    """Point-in-time utilization snapshot across all Cost Guard dimensions."""

    model_config = ConfigDict(frozen=True)
    spent_usd: Money
    steps_used: int
    elapsed_seconds: int
    max_usd: Money
    max_steps: int
    max_seconds: int
    usd_pct: float
    steps_pct: float
    seconds_pct: float
    max_pct: float
    exceeded: bool
    exceeded_dimensions: tuple[BudgetDimension, ...]
    warnings_emitted: tuple[int, ...]


class BudgetExceededError(AppError):
    """Raised when a task reaches or exceeds 100% of any Cost Guard budget limit."""

    def __init__(self, dims: Iterable[BudgetDimension], status: BudgetStatus) -> None:
        self.dimensions, self.status = tuple(dims), status
        details = status.model_dump(mode="json", include=_ERR_KEYS)
        details["dimensions"] = [d.value for d in self.dimensions]
        msg = f"Cost Guard budget exhausted ({', '.join(details['dimensions'])})"
        hint = "Finalize with partial results and report budget limit to user"
        super().__init__(
            ErrorCode.QUOTA_EXCEEDED, msg, details=details, retryable=False, hint=hint
        )


def _check_dec(value: object, label: str, *, allow_zero: bool = True) -> Decimal:
    if isinstance(value, bool | float) or not isinstance(value, Decimal):
        raise TypeError(f"{label} must be Decimal, not {type(value).__name__}")
    if (allow_zero and value < 0) or (not allow_zero and value <= 0):
        raise ValueError(f"{label} out of allowed bounds")
    return value


class BudgetTracker:
    """Tracks USD spend, step count, and elapsed runtime against Cost Guard limits."""

    def __init__(
        self,
        *,
        budget: TaskBudget | None = None,
        usd: Decimal | None = None,
        steps: int | None = None,
        seconds: int | None = None,
        spent_usd: Decimal = Decimal("0"),
        steps_used: int = 0,
        elapsed_seconds: int = 0,
        emitted_warnings: Iterable[int] = (),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if steps_used < 0 or elapsed_seconds < 0:
            raise ValueError("steps_used and elapsed_seconds must be >= 0")
        mu = _lim.DEFAULT_TASK_BUDGET_USD
        if usd is not None:
            mu = _check_dec(usd, "usd", allow_zero=False)
        ms = _lim.DEFAULT_TASK_MAX_STEPS if steps is None else steps
        msec = _lim.DEFAULT_TASK_MAX_SECONDS if seconds is None else seconds
        self.budget = budget or TaskBudget(max_usd=mu, max_steps=ms, max_seconds=msec)
        self.spent_usd = _check_dec(spent_usd, "spent_usd", allow_zero=True)
        self.steps_used, self.elapsed_seconds = steps_used, elapsed_seconds
        allowed = set(_lim.BUDGET_WARNING_THRESHOLDS_PCT)
        self._emitted_warnings = {int(w) for w in emitted_warnings if int(w) in allowed}
        self._clock = clock
        self._started_at: float | None = None

    @classmethod
    def from_task_budget(cls, budget: TaskBudget, **kwargs: Any) -> BudgetTracker:
        """Create a BudgetTracker initialized from an existing TaskBudget."""
        return cls(budget=budget, **kwargs)

    @property
    def emitted_warnings(self) -> tuple[int, ...]:
        return tuple(sorted(self._emitted_warnings))

    def start_timer(self) -> None:
        """Anchor monotonic wall-clock tracking from current elapsed_seconds."""
        self._started_at = self._clock() - float(self.elapsed_seconds)

    def sync_elapsed(self) -> int:
        """Update elapsed_seconds from monotonic clock if timer was started."""
        if self._started_at is not None:
            measured = int(max(0.0, self._clock() - self._started_at))
            self.elapsed_seconds = max(self.elapsed_seconds, measured)
        return self.elapsed_seconds

    def record(
        self,
        *,
        cost_usd: Decimal = Decimal("0"),
        steps: int = 0,
        elapsed_seconds: int | None = None,
        add_seconds: int = 0,
    ) -> list[BudgetWarning]:
        """Record usage and return newly crossed 80%/95% BudgetWarnings."""
        valid = _check_dec(cost_usd, "cost_usd", allow_zero=True)
        if steps < 0 or add_seconds < 0 or (elapsed_seconds or 0) < 0:
            raise ValueError("steps, add_seconds, and elapsed_seconds must be >= 0")
        self.spent_usd += valid
        self.steps_used += steps
        if elapsed_seconds is not None:
            self.elapsed_seconds = max(self.elapsed_seconds, elapsed_seconds)
        elif add_seconds > 0:
            self.elapsed_seconds += add_seconds
        else:
            self.sync_elapsed()
        mx, su, max_pct = self.budget.max_usd, self.spent_usd, max(self._pcts())
        out: list[BudgetWarning] = []
        for t in _lim.BUDGET_WARNING_THRESHOLDS_PCT:
            if t not in self._emitted_warnings and max_pct >= float(t):
                self._emitted_warnings.add(t)
                pct: Literal[80, 95] = 80 if t == 80 else 95
                out.append(BudgetWarning(pct=pct, spent_usd=su, limit_usd=mx))
        return out

    def record_step(
        self, *, cost_usd: Decimal = Decimal("0"), elapsed_seconds: int | None = None
    ) -> list[BudgetWarning]:
        """Increment step count by 1 and record USD cost / elapsed time."""
        return self.record(cost_usd=cost_usd, steps=1, elapsed_seconds=elapsed_seconds)

    async def check_and_emit(
        self, task_id: TaskId, emitter: EventEmitterPort | None = None, **kwargs: Any
    ) -> list[BudgetWarning]:
        """Record usage, emit newly crossed BudgetWarning events, and return them."""
        warnings = self.record(**kwargs)
        if emitter is not None:
            for w in warnings:
                pl = w.model_dump(mode="json")
                await emitter.emit(task_id, EventType.budget_warning, pl)
        return warnings

    def _pcts(self) -> tuple[float, float, float]:
        b = self.budget
        u = float((self.spent_usd / b.max_usd) * Decimal("100"))
        st = (self.steps_used / b.max_steps) * 100.0
        return u, st, (self.elapsed_seconds / b.max_seconds) * 100.0

    def remaining(self) -> BudgetRemaining:
        """Return non-negative remaining USD, steps, and seconds allowance."""
        self.sync_elapsed()
        b = self.budget
        ru = max(Decimal("0"), b.max_usd - self.spent_usd)
        rs = max(0, b.max_steps - self.steps_used)
        rsec = max(0, b.max_seconds - self.elapsed_seconds)
        return BudgetRemaining(usd=ru, steps=rs, seconds=rsec)

    def exceeded_dimensions(self) -> tuple[BudgetDimension, ...]:
        """Return all budget dimensions at or above 100% of their limit."""
        self.sync_elapsed()
        b = self.budget
        checks = (
            (self.spent_usd >= b.max_usd, BudgetDimension.usd),
            (self.steps_used >= b.max_steps, BudgetDimension.steps),
            (self.elapsed_seconds >= b.max_seconds, BudgetDimension.seconds),
        )
        return tuple(dim for hit, dim in checks if hit)

    def exceeded(self) -> bool:
        """Return True if any Cost Guard budget dimension reached >= 100%."""
        return bool(self.exceeded_dimensions())

    def status(self) -> BudgetStatus:
        """Return a complete utilization snapshot across USD, steps, and seconds."""
        self.sync_elapsed()
        u, st, sec = self._pcts()
        dims = self.exceeded_dimensions()
        keys = ("usd_pct", "steps_pct", "seconds_pct", "max_pct")
        pct_vals = (u, st, sec, max(u, st, sec))
        d: dict[str, Any] = {
            **self.budget.model_dump(),
            "spent_usd": self.spent_usd,
            "steps_used": self.steps_used,
            "elapsed_seconds": self.elapsed_seconds,
            "exceeded": bool(dims),
            "exceeded_dimensions": dims,
            "warnings_emitted": self.emitted_warnings,
            **{k: round(v, 2) for k, v in zip(keys, pct_vals, strict=True)},
        }
        return BudgetStatus.model_validate(d)

    def raise_if_exceeded(self) -> None:
        """Raise BudgetExceededError if any Cost Guard limit reached 100%."""
        if dims := self.exceeded_dimensions():
            raise BudgetExceededError(dims, self.status())


Budget = BudgetTracker
__all__ = (
    "Budget BudgetDimension BudgetExceededError BudgetRemaining "
    "BudgetStatus BudgetTracker"
).split()
