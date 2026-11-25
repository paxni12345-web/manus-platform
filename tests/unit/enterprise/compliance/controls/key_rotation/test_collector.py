"""Unit tests for `key_rotation` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.key_rotation.collector import (
    KeyRotationCollector,
    collect,
)


def test_key_rotation_collector_pass_and_fail() -> None:
    collector = KeyRotationCollector()
    assert collector.control.id == "key_rotation"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "key_rotation"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
