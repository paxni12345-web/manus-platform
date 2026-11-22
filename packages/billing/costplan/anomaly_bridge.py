"""Bridge forwarding abnormal cost spikes to cost/anomaly alerting.

Callers: run_ledger post-step hook, task completion watcher.
Constraints: Decimal ratio checks; decoupled from deferred E9 tables.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

_RATIO_QUANTUM: Final[Decimal] = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class CostAnomalyAlert:
    """Alert payload emitted when actual spend significantly exceeds estimate."""

    task_id: str
    user_id: str
    estimated_usd: Decimal
    actual_usd: Decimal
    ratio: Decimal
    severity: str
    message: str


def detect_cost_anomaly(
    *,
    task_id: str,
    user_id: str,
    estimated_usd: Decimal,
    actual_usd: Decimal,
    threshold_ratio: Decimal = Decimal("2.0"),
) -> CostAnomalyAlert | None:
    """Return a CostAnomalyAlert if actual_usd >= estimated_usd * threshold_ratio."""
    if estimated_usd <= Decimal("0") or actual_usd <= Decimal("0"):
        return None
    ratio = (actual_usd / estimated_usd).quantize(
        _RATIO_QUANTUM, rounding=ROUND_HALF_UP
    )
    if ratio < threshold_ratio:
        return None
    severity = "critical" if ratio >= Decimal("3.0") else "warning"
    return CostAnomalyAlert(
        task_id=task_id,
        user_id=user_id,
        estimated_usd=estimated_usd,
        actual_usd=actual_usd,
        ratio=ratio,
        severity=severity,
        message=(
            f"Task {task_id} actual spend ${actual_usd} is {ratio}x "
            f"of estimated ${estimated_usd}."
        ),
    )


__all__ = ["CostAnomalyAlert", "detect_cost_anomaly"]
