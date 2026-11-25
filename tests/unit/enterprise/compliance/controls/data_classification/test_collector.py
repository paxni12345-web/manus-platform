"""Unit tests for `data_classification` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.data_classification.collector import (
    DataClassificationCollector,
    collect,
)


def test_data_classification_collector_pass_and_fail() -> None:
    collector = DataClassificationCollector()
    assert collector.control.id == "data_classification"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "data_classification"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
