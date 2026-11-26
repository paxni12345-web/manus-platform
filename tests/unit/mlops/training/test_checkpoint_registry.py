"""Unit tests for CheckpointRegistry lineage traceability."""

from __future__ import annotations

import pytest

from packages.mlops.training.checkpoint_registry import (
    CheckpointRecord,
    CheckpointRegistry,
)


@pytest.mark.unit
def test_checkpoint_registry_full_lineage_traceable() -> None:
    registry = CheckpointRegistry()
    root = CheckpointRecord(
        checkpoint_id="ckpt_1",
        job_id="job_1",
        base_model="qwen2.5-7b",
        dataset_version="ds_v1",
        method="sft",
        hparams={"lr": 2e-5},
        artifact_uri="s3://ckpts/ckpt_1",
        metrics={"eval": 0.78},
    )
    child = CheckpointRecord(
        checkpoint_id="ckpt_2",
        job_id="job_2",
        base_model="qwen2.5-7b",
        dataset_version="ds_v2",
        method="dpo",
        hparams={"beta": 0.1},
        artifact_uri="s3://ckpts/ckpt_2",
        metrics={"eval": 0.85},
        parent_checkpoint_id="ckpt_1",
    )
    registry.register(root)
    registry.register(child)

    chain = registry.lineage("ckpt_2")
    assert [c.checkpoint_id for c in chain] == ["ckpt_1", "ckpt_2"]
    assert chain[0].dataset_version == "ds_v1"
    assert chain[1].dataset_version == "ds_v2"
