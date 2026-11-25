"""Unit tests for `network_segmentation` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.network_segmentation.collector import (
    NetworkSegmentationCollector,
    collect,
)


def test_network_segmentation_collector_pass_and_fail() -> None:
    collector = NetworkSegmentationCollector()
    assert collector.control.id == "network_segmentation"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "network_segmentation"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
