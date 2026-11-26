"""Pure-stdlib bootstrap confidence intervals and statistical significance testing."""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BootstrapCI:
    mean: float
    lower: float
    upper: float
    confidence_level: float
    sample_size: int
    small_sample_warning: bool


@dataclass(frozen=True, slots=True)
class SignificanceResult:
    mean_diff: float
    ci_lower: float
    ci_upper: float
    p_value: float
    significant: bool
    sample_size_a: int
    sample_size_b: int
    warnings: tuple[str, ...] = ()


def bootstrap_ci(
    samples: list[float],
    *,
    confidence_level: float = 0.95,
    n_resamples: int = 1000,
    seed: int = 42,
    min_recommended_n: int = 30,
) -> BootstrapCI:
    """Compute percentile bootstrap CI for the sample mean using pure stdlib."""
    if not samples:
        raise ValueError("samples must not be empty")
    if not 0.0 < confidence_level < 1.0:
        raise ValueError("confidence_level must be in (0, 1)")

    rng = random.Random(seed)  # noqa: S311
    n = len(samples)
    means: list[float] = []
    for _ in range(n_resamples):
        draw = [samples[rng.randrange(n)] for _ in range(n)]
        means.append(statistics.fmean(draw))
    means.sort()

    alpha = 1.0 - confidence_level
    lo_idx = max(0, int(math.floor((alpha / 2.0) * n_resamples)))
    hi_idx = min(n_resamples - 1, int(math.ceil((1.0 - alpha / 2.0) * n_resamples)) - 1)
    return BootstrapCI(
        mean=statistics.fmean(samples),
        lower=means[lo_idx],
        upper=means[hi_idx],
        confidence_level=confidence_level,
        sample_size=n,
        small_sample_warning=n < min_recommended_n,
    )


def compare_significance(
    baseline: list[float],
    candidate: list[float],
    *,
    alpha: float = 0.05,
    n_resamples: int = 1000,
    seed: int = 42,
    min_recommended_n: int = 30,
) -> SignificanceResult:
    """Bootstrap difference-of-means and two-sided permutation/bootstrap p-value."""
    if not baseline or not candidate:
        raise ValueError("baseline and candidate must both be non-empty")

    warnings: list[str] = []
    if len(baseline) < min_recommended_n or len(candidate) < min_recommended_n:
        warnings.append(
            f"Small sample size (baseline={len(baseline)}, candidate={len(candidate)}, "
            f"recommended>={min_recommended_n}); statistical power may be low."
        )

    rng = random.Random(seed)  # noqa: S311
    obs_diff = statistics.fmean(candidate) - statistics.fmean(baseline)
    na, nb = len(baseline), len(candidate)

    diffs: list[float] = []
    for _ in range(n_resamples):
        ba = [baseline[rng.randrange(na)] for _ in range(na)]
        ca = [candidate[rng.randrange(nb)] for _ in range(nb)]
        diffs.append(statistics.fmean(ca) - statistics.fmean(ba))
    diffs.sort()

    lo_idx = max(0, int(math.floor((alpha / 2.0) * n_resamples)))
    hi_idx = min(n_resamples - 1, int(math.ceil((1.0 - alpha / 2.0) * n_resamples)) - 1)
    ci_lower, ci_upper = diffs[lo_idx], diffs[hi_idx]

    # Centered null bootstrap for two-sided p-value
    centered_diffs = [d - obs_diff for d in diffs]
    extreme = sum(1 for d in centered_diffs if abs(d) >= abs(obs_diff))
    p_value = (extreme + 1) / (n_resamples + 1)

    return SignificanceResult(
        mean_diff=obs_diff,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        p_value=p_value,
        significant=(p_value < alpha) and not (ci_lower <= 0.0 <= ci_upper),
        sample_size_a=na,
        sample_size_b=nb,
        warnings=tuple(warnings),
    )
