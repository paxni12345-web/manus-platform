"""Unit tests for experiment reproducibility manifest and rerun verification."""

from __future__ import annotations

import random

from packages.mlops.experiments.reproducibility import (
    capture_repro_manifest,
    verify_reproducibility,
)


def test_rerun_with_same_manifest_produces_close_results() -> None:
    manifest = capture_repro_manifest(seed=2026, commit_sha="abcdef1234567")

    def stochastic_eval(rng: random.Random) -> dict[str, float]:
        scores = [0.8 + rng.uniform(-0.05, 0.05) for _ in range(20)]
        return {"mean_score": sum(scores) / len(scores)}

    result = verify_reproducibility(manifest, stochastic_eval, tolerance=1e-9)

    assert result.reproducible is True
    assert result.max_abs_diff <= 1e-9
    assert result.first_metrics == result.rerun_metrics
