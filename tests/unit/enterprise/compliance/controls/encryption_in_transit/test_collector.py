"""Unit tests for `encryption_in_transit` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.encryption_in_transit.collector import (
    EncryptionInTransitCollector,
    collect,
)


def test_encryption_in_transit_collector_pass_and_fail() -> None:
    collector = EncryptionInTransitCollector()
    assert collector.control.id == "encryption_in_transit"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "encryption_in_transit"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
