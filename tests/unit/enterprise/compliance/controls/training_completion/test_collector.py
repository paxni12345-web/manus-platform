"""Unit tests for `training_completion` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.training_completion.collector import (
    TrainingCompletionCollector,
    collect,
)


def test_training_completion_collector_pass_and_fail() -> None:
    collector = TrainingCompletionCollector()
    assert collector.control.id == "training_completion"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "training_completion"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
