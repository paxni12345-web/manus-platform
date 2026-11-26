"""Unit tests for TrainingOrchestrator resume without duplicate billing."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.mlops import TrainingMethod
from packages.mlops.training.job_spec import build_job_spec
from packages.mlops.training.orchestrator import TrainingOrchestrator
from packages.mlops.training.providers.base import OfflineProviderAdapter


@pytest.mark.unit
def test_resume_after_mid_run_failure_does_not_double_bill() -> None:
    spec = build_job_spec(
        base_model="llama3-8b",
        dataset_version="ds_v2",
        method=TrainingMethod.sft,
        budget_usd=Decimal("100.00"),
        provider="offline",
    )
    provider = OfflineProviderAdapter(total_steps=4, fail_first_attempt_at_step=2)
    orchestrator = TrainingOrchestrator(provider)

    first_run = orchestrator.run_until_terminal(spec)
    assert first_run.state == "failed"
    assert first_run.completed_steps == 2
    assert first_run.total_billed_usd == Decimal("50.00")

    resumed_run = orchestrator.run_until_terminal(spec)
    assert resumed_run.state == "succeeded"
    assert resumed_run.completed_steps == 4
    assert resumed_run.total_billed_usd == Decimal("100.00")
    assert len(resumed_run.job_ids) == 2

    ckpt = orchestrator.fetch_latest_checkpoint(spec.id)
    assert ckpt.completed_steps == 4
