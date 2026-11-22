"""E39 Cost Planning engine: step estimation, forecasting, quotes, and budgets.

Callers: API cost_estimates router, planner_hook, run_ledger, and unit tests.
Constraints: Strictly Decimal math; decoupled from deferred E9 credit/stripe tables.
"""

from __future__ import annotations

from packages.billing.costplan.anomaly_bridge import (
    CostAnomalyAlert,
    detect_cost_anomaly,
)
from packages.billing.costplan.budget_negotiator import (
    BudgetNegotiator,
    NegotiationState,
)
from packages.billing.costplan.cost_explainer import CostExplanation, explain_cost
from packages.billing.costplan.estimator_calibration import (
    CalibrationReport,
    CalibrationSample,
    calibrate_multipliers,
)
from packages.billing.costplan.plan_forecast import PlanForecastInput, forecast_plan
from packages.billing.costplan.planner_hook import (
    PlannerBudgetContext,
    PlanOption,
    build_planner_budget_context,
)
from packages.billing.costplan.pricing_changelog import (
    PriceChangeEntry,
    PricingChangelog,
)
from packages.billing.costplan.quote_before_run import (
    QuoteCheckResult,
    QuoteGate,
    QuotePolicy,
)
from packages.billing.costplan.reserve_tuner import ReserveDecision, tune_reserve
from packages.billing.costplan.run_ledger import RunLedger, StepCostEntry
from packages.billing.costplan.savings_advisor import SavingsCandidate, advise_savings
from packages.billing.costplan.step_estimator import (
    HistoricalStepCost,
    StepEstimateResult,
    StepEstimator,
    StepInput,
    StepKind,
)
from packages.billing.costplan.team_budgets import (
    TeamBudgetPolicy,
    TeamBudgetStatus,
    evaluate_team_budget,
)

__all__ = [
    "BudgetNegotiator",
    "CalibrationReport",
    "CalibrationSample",
    "CostAnomalyAlert",
    "CostExplanation",
    "HistoricalStepCost",
    "NegotiationState",
    "PlanForecastInput",
    "PlanOption",
    "PlannerBudgetContext",
    "PriceChangeEntry",
    "PricingChangelog",
    "QuoteCheckResult",
    "QuoteGate",
    "QuotePolicy",
    "ReserveDecision",
    "RunLedger",
    "SavingsCandidate",
    "StepCostEntry",
    "StepEstimateResult",
    "StepEstimator",
    "StepInput",
    "StepKind",
    "TeamBudgetPolicy",
    "TeamBudgetStatus",
    "advise_savings",
    "build_planner_budget_context",
    "calibrate_multipliers",
    "detect_cost_anomaly",
    "evaluate_team_budget",
    "explain_cost",
    "forecast_plan",
    "tune_reserve",
]
