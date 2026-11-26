"""Dedicated heavy MLOps worker for dataset builds, training jobs, and eval matrices.

Callers: apps.worker.main and test_mlops_worker.
Constraints: Idempotent resume on worker restart without duplicate training billing.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.mlops import DatasetSpec, TrainingJobSpec


@dataclass
class TrainingExecutionState:
    """Persistent checkpoint and billing state for an idempotent training job."""

    run_id: str
    state: str = "queued"
    checkpoint_ref: str | None = None
    completed_steps: int = 0
    total_steps: int = 10
    billed_steps: set[int] = field(default_factory=set)
    total_cost: Decimal = Decimal("0.00")


class MLOpsWorker:
    """Isolated worker for heavy dataset assembly, training, and eval matrix runs."""

    def __init__(
        self,
        *,
        step_executor: Callable[[TrainingJobSpec, int], Decimal] | None = None,
    ) -> None:
        self._step_executor = step_executor or (lambda _spec, _step: Decimal("1.00"))
        self.runs: dict[str, TrainingExecutionState] = {}
        self.billing_ledger: list[tuple[str, int, Decimal]] = []

    def build_dataset(
        self,
        spec: DatasetSpec,
        trajectory_ids: list[str],
    ) -> dict[str, Any]:
        """Assemble a versioned dataset snapshot from consented trajectory IDs."""
        unique_ids = list(dict.fromkeys(trajectory_ids))
        return {
            "dataset_id": spec.id,
            "name": spec.name,
            "version": spec.version,
            "row_count": len(unique_ids),
            "trajectory_ids": unique_ids,
            "built_at": utc_now().isoformat(),
        }

    def run_training_job(
        self,
        spec: TrainingJobSpec,
        *,
        total_steps: int = 4,
    ) -> TrainingExecutionState:
        """Execute or resume a training job idempotently without double billing."""
        state = self.runs.get(spec.id)
        if state is None:
            state = TrainingExecutionState(run_id=spec.id, total_steps=total_steps)
            self.runs[spec.id] = state
        if state.state == "completed":
            return state

        state.state = "running"
        start_step = state.completed_steps + 1
        for step in range(start_step, state.total_steps + 1):
            step_cost = self._step_executor(spec, step)
            if step not in state.billed_steps:
                if state.total_cost + step_cost > spec.budget_usd:
                    state.state = "budget_exceeded"
                    raise AppError(
                        ErrorCode.QUOTA_EXCEEDED,
                        f"Training run {spec.id} exceeded budget {spec.budget_usd}.",
                    )
                state.billed_steps.add(step)
                state.total_cost += step_cost
                self.billing_ledger.append((spec.id, step, step_cost))
            state.completed_steps = step
            state.checkpoint_ref = f"s3://mlops-checkpoints/{spec.id}/step-{step}"

        state.state = "completed"
        return state

    def run_eval_matrix(
        self,
        *,
        experiment_name: str,
        models: list[str],
        suites: list[str],
        evaluator: Callable[[str, str], float] | None = None,
    ) -> list[dict[str, Any]]:
        """Run an evaluation matrix across candidate models and benchmark suites."""
        eval_fn = evaluator or (lambda _m, _s: 0.90)
        results: list[dict[str, Any]] = []
        for model in models:
            for suite in suites:
                results.append(
                    {
                        "experiment": experiment_name,
                        "model": model,
                        "suite": suite,
                        "score": eval_fn(model, suite),
                    }
                )
        return results


__all__ = ["MLOpsWorker", "TrainingExecutionState"]
