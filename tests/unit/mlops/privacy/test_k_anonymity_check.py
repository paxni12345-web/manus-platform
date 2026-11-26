"""Unit tests for k-anonymity suppression and merging."""

from __future__ import annotations

from packages.mlops.privacy.k_anonymity_check import enforce_k_anonymity


def test_small_groups_suppressed_or_merged() -> None:
    rows = (
        {"region": "BKK", "plan": "pro", "count": 10},
        {"region": "BKK", "plan": "pro", "count": 12},
        {"region": "BKK", "plan": "pro", "count": 8},
        {"region": "CNX", "plan": "enterprise", "count": 1},
    )

    suppressed = enforce_k_anonymity(
        rows, quasi_identifiers=("region", "plan"), k=3, mode="suppress"
    )
    assert suppressed.suppressed_count == 1
    assert len(suppressed.rows) == 3

    merged = enforce_k_anonymity(
        rows, quasi_identifiers=("region", "plan"), k=3, mode="merge"
    )
    assert merged.merged_count == 1
    assert len(merged.rows) == 4
    assert merged.rows[-1]["region"] == "OTHER"
    assert merged.rows[-1]["plan"] == "OTHER"
