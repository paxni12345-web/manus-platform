"""Unit tests for MLOpsWorker: crash recovery resumes without duplicate billing."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.worker.mlops_worker import MLOpsWorker
from packages.contracts.mlops import TrainingJobSpec, TrainingMethod


def test_mlops_worker_resumes_after_crash_without_duplicate_billing() -> None:
    """Crashing mid-run and resuming completes steps with exact single billing."""
    attempts = {"step2": 0}

    def flaky_step(_spec: TrainingJobSpec, step: int) -> Decimal:
        if step == 2 and attempts["step2"] == 0:
            attempts["step2"] += 1
            raise RuntimeError("worker OOM crash")
        return Decimal("2.50")

    worker = MLOpsWorker(step_executor=flaky_step)
    spec = TrainingJobSpec(
        id="train-1",
        base_model="qwen2.5-7b",
        dataset_version="agent-sft:v1",
        method=TrainingMethod.lora,
        budget_usd=Decimal("50.00"),
    )

    with pytest.raises(RuntimeError, match="worker OOM crash"):
        worker.run_training_job(spec, total_steps=4)

    mid = worker.runs["train-1"]
    assert mid.completed_steps == 1
    assert mid.checkpoint_ref == "s3://mlops-checkpoints/train-1/step-1"
    assert mid.total_cost == Decimal("2.50")

    resumed = worker.run_training_job(spec, total_steps=4)
    assert resumed.state == "completed"
    assert resumed.completed_steps == 4
    assert resumed.total_cost == Decimal("10.00")
    assert len(worker.billing_ledger) == 4
    assert [s for _, s, _ in worker.billing_ledger] == [1, 2, 3, 4]

    # Re-running a completed job is a no-op with zero additional charges
    again = worker.run_training_job(spec, total_steps=4)
    assert again.total_cost == Decimal("10.00")
    assert len(worker.billing_ledger) == 4
