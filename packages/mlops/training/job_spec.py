"""Training job specification builder and hard budget cap validator."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.mlops import TrainingJobSpec, TrainingMethod

DEFAULT_MAX_BUDGET_USD = Decimal("5000.00")


class BudgetExceededError(ValueError):
    """Raised when a training job's requested budget exceeds the allowed cap."""


def validate_job_spec(
    spec: TrainingJobSpec,
    *,
    max_budget_usd: Decimal = DEFAULT_MAX_BUDGET_USD,
) -> TrainingJobSpec:
    """Validate that `spec.budget_usd` does not exceed `max_budget_usd`."""
    if spec.budget_usd <= Decimal("0"):
        raise ValueError(f"budget_usd must be positive, got {spec.budget_usd}")
    if spec.budget_usd > max_budget_usd:
        raise BudgetExceededError(
            f"Requested budget ${spec.budget_usd} exceeds cap ${max_budget_usd}"
        )
    return spec


def build_job_spec(
    *,
    base_model: str,
    dataset_version: str,
    method: TrainingMethod | str,
    budget_usd: Decimal,
    hparams: dict[str, str | int | float | bool] | None = None,
    provider: str = "local_trl",
    max_budget_usd: Decimal = DEFAULT_MAX_BUDGET_USD,
) -> TrainingJobSpec:
    """Construct and validate a TrainingJobSpec against the budget cap."""
    resolved_method = (
        method if isinstance(method, TrainingMethod) else TrainingMethod(method)
    )
    if budget_usd > max_budget_usd:
        raise BudgetExceededError(
            f"Requested budget ${budget_usd} exceeds cap ${max_budget_usd}"
        )
    spec = TrainingJobSpec(
        base_model=base_model,
        dataset_version=dataset_version,
        method=resolved_method,
        hparams=dict(hparams or {}),
        budget_usd=budget_usd,
        provider=provider,
    )
    return validate_job_spec(spec, max_budget_usd=max_budget_usd)
