"""Unit tests for pure-Python CPU-runnable local_trl tiny trainer."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.mlops.training.providers.local_trl import (
    TinyTrainingSample,
    run_tiny_training_steps,
)


@pytest.mark.unit
def test_local_trl_tiny_training_runs_on_cpu_and_reduces_loss(tmp_path: Path) -> None:
    samples = [
        TinyTrainingSample(features=(1.0, 0.0), target=2.0),
        TinyTrainingSample(features=(0.0, 1.0), target=-1.0),
        TinyTrainingSample(features=(1.0, 1.0), target=1.0),
    ]
    result = run_tiny_training_steps(
        samples,
        epochs=15,
        learning_rate=0.1,
        seed=7,
        output_dir=tmp_path,
    )
    assert result.steps_run == 45
    assert result.final_loss < result.initial_loss
    assert result.checkpoint_path is not None
    assert result.checkpoint_path.exists()
