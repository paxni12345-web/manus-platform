"""Tests for E22 MLOps contracts and Rule #19 privacy enforcement."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.mlops import (
    ConsentScope,
    DatasetSpec,
    ExperimentRun,
    PromptVersion,
    RolloutConfig,
    RolloutStage,
    TrainingJobSpec,
    TrainingMethod,
    TrajectoryRef,
)


def test_trajectory_requires_explicit_consent() -> None:
    traj = TrajectoryRef(
        task_id="tsk_1",
        owner_hash="h" * 32,
        region="ap-southeast-1",
        consent_scope=ConsentScope.training_redacted,
        storage_key="s3://traj/ap-southeast-1/1.parquet",
        step_count=4,
    )
    assert traj.redacted is True

    with pytest.raises(ValidationError):
        TrajectoryRef(
            task_id="tsk_1",
            owner_hash="h" * 32,
            region="ap-southeast-1",
            consent_scope=ConsentScope.none,
            storage_key="s3://traj/1.parquet",
        )


def test_dataset_rejects_raw_pii_columns_in_recipe() -> None:
    with pytest.raises(ValidationError):
        DatasetSpec(
            name="sft-v1",
            version="1.0.0",
            recipe={"columns": ["task_id", "email"]},
            card_key="cards/sft-v1.md",
            created_by="mlops_bot",
        )


def test_training_rollout_experiment_and_prompt() -> None:
    spec = TrainingJobSpec(
        base_model="qwen-32b",
        dataset_version="sft-v1:1.0.0",
        method=TrainingMethod.lora,
        budget_usd=Decimal("250.00"),
    )
    run = ExperimentRun(
        name="lora-exp-1",
        metrics={"pass_rate": 0.91},
        seed=42,
        commit_sha="001cfe2",
    )
    rollout = RolloutConfig(
        subject_type="model",
        subject_ref=spec.id,
        stage=RolloutStage.shadow,
    )
    prompt = PromptVersion(
        name="planner-th",
        version="v2",
        body_ref="prompts/planner-th/v2.txt",
        eval_ref="evals/planner-th-v2.json",
        owner="team-ml",
    )
    assert rollout.stage == RolloutStage.shadow
    assert run.seed == 42
    assert prompt.version == "v2"
