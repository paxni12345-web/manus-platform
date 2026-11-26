"""Unit tests for PreferenceBuilder."""

from __future__ import annotations

from packages.mlops.datasets.preference_builder import (
    PreferenceBuilder,
    PreferenceCandidate,
    PreferenceSource,
)


def test_preference_pair_respects_criteria_and_never_swaps() -> None:
    builder = PreferenceBuilder(min_margin=0.2)
    candidates = (
        PreferenceCandidate(
            prompt_id="p1",
            prompt="Write a Thai greeting",
            response_a="สวัสดีครับ ยินดีให้บริการ",
            response_b="ไม่รู้",
            score_a=0.95,
            score_b=0.2,
            approved_a=True,
            approved_b=False,
            source=PreferenceSource.approval_decision,
        ),
        PreferenceCandidate(
            prompt_id="p2",
            prompt="Tie case",
            response_a="opt a",
            response_b="opt b",
            score_a=0.51,
            score_b=0.50,
        ),
    )
    pairs = builder.build(candidates)
    assert len(pairs) == 1
    assert pairs[0].chosen == "สวัสดีครับ ยินดีให้บริการ"
    assert pairs[0].rejected == "ไม่รู้"
