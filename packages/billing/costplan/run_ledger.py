"""Per-step run cost ledger tracking estimated vs actual Decimal USD spend.

Callers: task runner, usage_recorder reconciliation, API cost endpoint.
Constraints: Exact Decimal arithmetic; reconciles 1:1 with billed total.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class StepCostEntry:
    """Single step entry comparing estimated vs actual USD cost."""

    step_seq: int
    label: str
    kind: str
    estimated_usd: Decimal
    actual_usd: Decimal


class RunLedger:
    """In-run ledger accumulating step-level estimated and actual USD costs."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        self._entries: list[StepCostEntry] = []

    @property
    def entries(self) -> tuple[StepCostEntry, ...]:
        """Return immutable snapshot of recorded step entries."""
        return tuple(self._entries)

    def record_step(
        self,
        *,
        step_seq: int,
        label: str,
        kind: str,
        estimated_usd: Decimal,
        actual_usd: Decimal,
    ) -> StepCostEntry:
        """Append a step cost entry with quantized Decimal values."""
        if estimated_usd < Decimal("0") or actual_usd < Decimal("0"):
            raise ValueError("Step costs must be non-negative")
        entry = StepCostEntry(
            step_seq=step_seq,
            label=label,
            kind=kind,
            estimated_usd=_quantize(estimated_usd),
            actual_usd=_quantize(actual_usd),
        )
        self._entries.append(entry)
        return entry

    def total_estimated(self) -> Decimal:
        """Return sum of all estimated step costs."""
        return _quantize(sum((e.estimated_usd for e in self._entries), Decimal("0")))

    def total_actual(self) -> Decimal:
        """Return sum of all actual step costs."""
        return _quantize(sum((e.actual_usd for e in self._entries), Decimal("0")))

    def variance_usd(self) -> Decimal:
        """Return actual minus estimated total USD."""
        return _quantize(self.total_actual() - self.total_estimated())

    def reconcile_with_billing(self, billed_total_usd: Decimal) -> bool:
        """Return True iff ledger actual total equals billed_total_usd."""
        return self.total_actual() == _quantize(billed_total_usd)


__all__ = ["RunLedger", "StepCostEntry"]
