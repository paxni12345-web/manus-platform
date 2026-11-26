"""Integration test: MLOps training job crash mid-run and idempotent resume."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.worker.mlops_worker import MLOpsWorker
from packages.contracts.mlops import TrainingJobSpec, TrainingMethod


@pytest.mark.integration
def test_mlops_training_job_resumes_from_checkpoint_without_double_billing() -> None:
    crashed_once = False

    def flaky_step_executor(_spec: TrainingJobSpec, step: int) -> Decimal:
        nonlocal crashed_once
        if step == 3 and not crashed_once:
            crashed_once = True
            raise RuntimeError("GPU worker preempted at step 3")
        return Decimal("1.00")

    worker = MLOpsWorker(step_executor=flaky_step_executor)
    spec = TrainingJobSpec(
        id="train-job-1",
        base_model="qwen-2.5-7b",
        dataset_version="sft-clean:1.0.1",
        method=TrainingMethod.lora,
        budget_usd=Decimal("10.00"),
    )

    with pytest.raises(RuntimeError, match="GPU worker preempted"):
        worker.run_training_job(spec, total_steps=4)

    partial = worker.runs[spec.id]
    assert partial.completed_steps == 2
    assert partial.billed_steps == {1, 2}
    assert partial.checkpoint_ref == "s3://mlops-checkpoints/train-job-1/step-2"
    assert partial.total_cost == Decimal("2.00")

    # Resume same job: steps 1 & 2 are not re-executed or double-billed
    resumed = worker.run_training_job(spec, total_steps=4)
    assert resumed.state == "completed"
    assert resumed.completed_steps == 4
    assert resumed.billed_steps == {1, 2, 3, 4}
    assert resumed.total_cost == Decimal("4.00")
    assert resumed.checkpoint_ref == "s3://mlops-checkpoints/train-job-1/step-4"
    assert len(worker.billing_ledger) == 4
