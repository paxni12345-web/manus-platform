"""FastAPI router for pre-run cost estimation and task cost comparison.

Callers: apps.api.main, web cost components, and router unit tests.
Constraints: POST /v1/tasks/estimate creates NO task; GET enforces owner IDOR.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.billing.costplan.cost_explainer import explain_cost
from packages.billing.costplan.plan_forecast import PlanForecastInput, forecast_plan
from packages.billing.costplan.savings_advisor import advise_savings
from packages.billing.costplan.step_estimator import StepEstimator, StepInput, StepKind
from packages.contracts.costplan import CostDriver, CostEstimate, SavingsTip
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/tasks", tags=["cost_estimates"])


class StepEstimateIn(BaseModel):
    """Planned step input for pre-run cost estimation."""

    kind: StepKind = StepKind.llm
    label: str = Field(min_length=1, max_length=256)
    model_id: str | None = Field(default=None, max_length=128)
    estimated_tokens_in: int = Field(default=0, ge=0)
    estimated_tokens_out: int = Field(default=0, ge=0)
    units: int = Field(default=1, ge=1)


class TaskEstimateRequestIn(BaseModel):
    """Payload for POST /v1/tasks/estimate (creates no task)."""

    prompt: str = Field(default="", max_length=10_000)
    steps: list[StepEstimateIn] = Field(default_factory=list)
    risk_factors: list[str] = Field(default_factory=list)


class TaskEstimateOut(BaseModel):
    """Pre-run cost estimate response with tips and explanation."""

    estimate: CostEstimate
    tips: list[SavingsTip]
    explanation: str
    task_created: bool = False


class TaskCostComparisonOut(BaseModel):
    """Actual vs estimated cost comparison for an existing task."""

    task_id: str
    min_usd: Decimal
    likely_usd: Decimal
    max_usd: Decimal
    actual_usd: Decimal | None
    variance_usd: Decimal | None
    drivers: list[CostDriver]
    explanation: str


def _get_cost_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "cost_estimates_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.cost_estimates_store = created
    return created


@router.post("/estimate", response_model=TaskEstimateOut)
def estimate_task_cost(
    body: TaskEstimateRequestIn,
    _user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> TaskEstimateOut:
    """Estimate task cost before submission without creating a task."""
    step_inputs = [
        StepInput(
            kind=s.kind,
            label=s.label,
            model_id=s.model_id,
            estimated_tokens_in=s.estimated_tokens_in,
            estimated_tokens_out=s.estimated_tokens_out,
            units=s.units,
        )
        for s in body.steps
    ]
    if not step_inputs:
        step_inputs = [StepInput(kind=StepKind.llm, label="default_reasoning", units=1)]

    estimator = StepEstimator()
    raw_estimate = forecast_plan(
        estimator,
        PlanForecastInput(steps=step_inputs, risk_factors=body.risk_factors),
    )
    tips = advise_savings(raw_estimate)
    explained = explain_cost(raw_estimate.drivers, total_usd=raw_estimate.likely_usd)
    estimate = raw_estimate.model_copy(
        update={"tips": tips, "drivers": explained.drivers}
    )
    return TaskEstimateOut(
        estimate=estimate,
        tips=tips,
        explanation=explained.summary_text,
        task_created=False,
    )


@router.get("/{task_id}/cost", response_model=TaskCostComparisonOut)
def get_task_cost(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_cost_store)],
) -> TaskCostComparisonOut:
    """Return estimated vs actual cost for task_id owned by authenticated user."""
    rec = store.get(task_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Task cost record not found")

    likely = Decimal(str(rec["likely_usd"]))
    actual_raw = rec.get("actual_usd")
    actual = Decimal(str(actual_raw)) if actual_raw is not None else None
    variance = (actual - likely) if actual is not None else None
    drivers = [CostDriver.model_validate(d) for d in rec.get("drivers", [])]
    explained = explain_cost(drivers, total_usd=likely)
    return TaskCostComparisonOut(
        task_id=task_id,
        min_usd=Decimal(str(rec["min_usd"])),
        likely_usd=likely,
        max_usd=Decimal(str(rec["max_usd"])),
        actual_usd=actual,
        variance_usd=variance,
        drivers=explained.drivers,
        explanation=explained.summary_text,
    )


__all__ = [
    "StepEstimateIn",
    "TaskCostComparisonOut",
    "TaskEstimateOut",
    "TaskEstimateRequestIn",
    "estimate_task_cost",
    "get_task_cost",
    "router",
]
