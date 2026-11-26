"""Unit tests for TrainingJobSpec builder and budget cap enforcement."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.mlops import TrainingMethod
from packages.mlops.training.job_spec import BudgetExceededError, build_job_spec


@pytest.mark.unit
def test_rejects_budget_exceeding_cap() -> None:
    ok = build_job_spec(
        base_model="qwen2.5-7b",
        dataset_version="ds_v1",
        method=TrainingMethod.lora,
        budget_usd=Decimal("500.00"),
        max_budget_usd=Decimal("1000.00"),
    )
    assert ok.budget_usd == Decimal("500.00")

    with pytest.raises(BudgetExceededError, match="exceeds cap"):
        build_job_spec(
            base_model="qwen2.5-7b",
            dataset_version="ds_v1",
            method="sft",
            budget_usd=Decimal("1500.00"),
            max_budget_usd=Decimal("1000.00"),
        )
