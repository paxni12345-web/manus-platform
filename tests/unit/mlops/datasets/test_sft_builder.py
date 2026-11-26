"""Unit tests for SftBuilder."""

from __future__ import annotations

from packages.mlops.capture.schema import TrajectoryOutcome
from packages.mlops.datasets.sft_builder import SftBuilder, SftCandidate


def test_failed_and_low_score_examples_excluded() -> None:
    builder = SftBuilder(min_score=0.8)
    candidates = (
        SftCandidate("t1", "Summarize", "Summary text", TrajectoryOutcome.success, 0.9),
        SftCandidate("t2", "Broken", "Error", TrajectoryOutcome.failure, 0.95),
        SftCandidate("t3", "Weak", "Meh", TrajectoryOutcome.success, 0.5),
    )
    examples = builder.build(candidates)
    assert len(examples) == 1
    assert examples[0].trajectory_id == "t1"
