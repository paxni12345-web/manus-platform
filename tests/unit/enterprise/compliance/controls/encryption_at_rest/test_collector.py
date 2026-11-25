"""Unit tests for `encryption_at_rest` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.encryption_at_rest.collector import (
    EncryptionAtRestCollector,
    collect,
)


def test_encryption_at_rest_collector_pass_and_fail() -> None:
    collector = EncryptionAtRestCollector()
    assert collector.control.id == "encryption_at_rest"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "encryption_at_rest"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
