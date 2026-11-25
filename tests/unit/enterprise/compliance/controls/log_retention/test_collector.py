"""Unit tests for `log_retention` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.log_retention.collector import (
    LogRetentionCollector,
    collect,
)


def test_log_retention_collector_pass_and_fail() -> None:
    collector = LogRetentionCollector()
    assert collector.control.id == "log_retention"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "log_retention"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
