"""Convert a planned step list into a min/likely/max CostEstimate with risk factors.

Callers: quote_before_run, API cost_estimates router.
Constraints: Strictly Decimal math; min_usd <= likely_usd <= max_usd.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.billing.costplan.cost_explainer import explain_cost
from packages.billing.costplan.step_estimator import StepEstimator, StepInput, StepKind
from packages.contracts.costplan import CostDriver, CostEstimate, SavingsTip

_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")

RISK_HIGH_MULTIPLIERS: Final[dict[str, Decimal]] = {
    "retries": Decimal("0.35"),
    "slow_web": Decimal("0.25"),
    "large_context": Decimal("0.30"),
    "dynamic_ui": Decimal("0.20"),
}


@dataclass(frozen=True, slots=True)
class PlanForecastInput:
    """Planned steps and risk tags used to build a CostEstimate."""

    steps: Sequence[StepInput]
    risk_factors: Sequence[str] = ()
    task_id: str | None = None


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


def forecast_plan(
    estimator: StepEstimator,
    plan: PlanForecastInput,
    tips: Sequence[SavingsTip] = (),
) -> CostEstimate:
    """Forecast min/likely/max USD range, confidence, and cost drivers."""
    step_results = estimator.estimate_steps(plan.steps)
    likely_usd = _quantize(sum((r.estimated_usd for r in step_results), Decimal("0")))

    low_factor = Decimal("0.75")
    high_uplift = Decimal("0.25")
    confidence = 0.85

    for risk in plan.risk_factors:
        uplift = RISK_HIGH_MULTIPLIERS.get(risk, Decimal("0.15"))
        high_uplift += uplift
        confidence -= 0.08

    min_usd = _quantize(likely_usd * low_factor)
    max_usd = _quantize(likely_usd * (Decimal("1") + high_uplift))
    if max_usd < likely_usd:
        max_usd = likely_usd
    if min_usd > likely_usd:
        min_usd = likely_usd

    clamped_confidence = max(0.1, min(0.95, round(confidence, 4)))

    by_kind: dict[StepKind, Decimal] = defaultdict(Decimal)
    for res in step_results:
        by_kind[res.kind] += res.estimated_usd

    raw_drivers = [
        CostDriver(
            category=kind.value,
            label=kind.value,
            estimated_usd=_quantize(amount),
            share_pct=Decimal("0"),
        )
        for kind, amount in sorted(by_kind.items(), key=lambda kv: kv[1], reverse=True)
    ]
    explained = explain_cost(raw_drivers, total_usd=likely_usd)

    return CostEstimate(
        task_id=plan.task_id,
        min_usd=min_usd,
        likely_usd=likely_usd,
        max_usd=max_usd,
        confidence=clamped_confidence,
        drivers=explained.drivers,
        tips=list(tips),
    )


__all__ = ["PlanForecastInput", "RISK_HIGH_MULTIPLIERS", "forecast_plan"]
