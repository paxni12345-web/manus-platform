"""Unit tests for `logging_enabled` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.logging_enabled.collector import (
    LoggingEnabledCollector,
    collect,
)


def test_logging_enabled_collector_pass_and_fail() -> None:
    collector = LoggingEnabledCollector()
    assert collector.control.id == "logging_enabled"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "logging_enabled"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
