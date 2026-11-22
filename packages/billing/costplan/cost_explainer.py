"""Human-readable cost breakdown explainer with percentages summing to 100%.

Callers: plan_forecast, API cost_estimates router, Web CostBreakdown.
Constraints: Decimal math only; non-empty driver percentages always sum to 100.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.contracts.costplan import CostDriver

_PCT_QUANTUM: Final[Decimal] = Decimal("0.01")
_HUNDRED: Final[Decimal] = Decimal("100.00")


@dataclass(frozen=True, slots=True)
class CostExplanation:
    """Normalized drivers whose share_pct sums to 100% plus human summary."""

    summary_text: str
    drivers: list[CostDriver]
    total_pct: Decimal


def explain_cost(
    drivers: Sequence[CostDriver],
    total_usd: Decimal | None = None,
) -> CostExplanation:
    """Normalize driver share_pct to sum exactly to 100.00% and format summary."""
    if not drivers:
        return CostExplanation(
            summary_text="No cost drivers recorded.", drivers=[], total_pct=Decimal("0")
        )

    base_total = (
        total_usd
        if total_usd is not None
        else sum((d.estimated_usd for d in drivers), Decimal("0"))
    )

    if base_total <= Decimal("0"):
        normalized = [
            CostDriver(
                category=d.category,
                label=d.label,
                estimated_usd=d.estimated_usd,
                share_pct=_HUNDRED if idx == 0 else Decimal("0.00"),
            )
            for idx, d in enumerate(drivers)
        ]
    else:
        raw_pcts = [
            ((d.estimated_usd / base_total) * Decimal("100")).quantize(
                _PCT_QUANTUM, rounding=ROUND_HALF_UP
            )
            for d in drivers
        ]
        remainder = _HUNDRED - sum(raw_pcts, Decimal("0"))
        if remainder != Decimal("0"):
            max_idx = max(range(len(drivers)), key=lambda i: drivers[i].estimated_usd)
            raw_pcts[max_idx] = max(Decimal("0.00"), raw_pcts[max_idx] + remainder)

        normalized = [
            CostDriver(
                category=d.category,
                label=d.label,
                estimated_usd=d.estimated_usd,
                share_pct=pct,
            )
            for d, pct in zip(drivers, raw_pcts, strict=True)
        ]

    parts = [
        f"{d.label} {d.share_pct:.0f}%"
        for d in normalized
        if d.share_pct > Decimal("0")
    ]
    summary = ", ".join(parts) if parts else "0% cost"
    total_pct = sum((d.share_pct for d in normalized), Decimal("0"))
    return CostExplanation(
        summary_text=summary, drivers=normalized, total_pct=total_pct
    )


__all__ = ["CostExplanation", "explain_cost"]
