"""Unit tests for rejection sampling."""

from __future__ import annotations

import pytest

from packages.mlops.training.distill.rejection_sampling import rejection_sample


@pytest.mark.unit
def test_rejection_sampling_keeps_only_verified_candidates() -> None:
    candidates = ["bad answer", "VALID: 42", "also wrong", "VALID: 99"]
    result = rejection_sample(
        "Compute answer",
        candidates,
        verifier=lambda text: text.startswith("VALID:"),
    )
    assert result.accepted == ("VALID: 42", "VALID: 99")
    assert result.total_candidates == 4
    assert result.rejected_count == 2
