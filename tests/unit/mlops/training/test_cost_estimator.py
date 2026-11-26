"""Unit tests for pre-training cost estimator."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.mlops import TrainingMethod
from packages.mlops.training.cost_estimator import estimate_training_cost
from packages.mlops.training.job_spec import build_job_spec


@pytest.mark.unit
def test_cost_estimate_range_covers_expected_actual_cost() -> None:
    spec = build_job_spec(
        base_model="qwen2.5-7b",
        dataset_version="ds_v1",
        method=TrainingMethod.sft,
        budget_usd=Decimal("200.00"),
        provider="together",
    )
    estimate = estimate_training_cost(spec, dataset_tokens=10_000_000, epochs=2)
    assert estimate.low_usd < estimate.expected_usd < estimate.high_usd
    simulated_actual = Decimal("52.00")
    assert estimate.covers(simulated_actual) is True
