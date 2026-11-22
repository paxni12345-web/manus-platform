"""Unit tests for evals/lab/bisect_regression.py logarithmic bisect."""

from __future__ import annotations

import math

from evals.lab.bisect_regression import bisect_regression


def test_bisect_finds_regression_within_log2_steps() -> None:
    n = 64
    revisions = [f"rev-{i:02d}" for i in range(n)]
    regression_idx = 41

    result = bisect_regression(
        revisions,
        lambda rev: int(rev.split("-")[1]) < regression_idx,
    )
    assert result.found is True
    assert result.bad_index == regression_idx
    assert result.bad_revision == "rev-41"
    assert result.probes <= math.ceil(math.log2(n))
