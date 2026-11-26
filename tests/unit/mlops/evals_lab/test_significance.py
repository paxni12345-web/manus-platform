"""Unit tests for bootstrap CI and significance testing."""

from __future__ import annotations

from packages.mlops.evals_lab.significance import bootstrap_ci, compare_significance


def test_small_sample_triggers_warning() -> None:
    ci = bootstrap_ci([0.8, 0.9, 0.85], n_resamples=200, min_recommended_n=30)
    assert ci.small_sample_warning is True

    sig = compare_significance(
        [0.5, 0.6], [0.8, 0.9], n_resamples=200, min_recommended_n=30
    )
    assert len(sig.warnings) == 1
    assert "Small sample size" in sig.warnings[0]


def test_large_separated_samples_are_significant() -> None:
    baseline = [0.40 + (i % 3) * 0.01 for i in range(40)]
    candidate = [0.85 + (i % 3) * 0.01 for i in range(40)]
    sig = compare_significance(baseline, candidate, n_resamples=500, seed=7)
    assert sig.significant is True
    assert sig.mean_diff > 0.4
    assert not sig.warnings
