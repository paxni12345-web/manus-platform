"""Unit tests for `secrets_rotation` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.secrets_rotation.collector import (
    SecretsRotationCollector,
    collect,
)


def test_secrets_rotation_collector_pass_and_fail() -> None:
    collector = SecretsRotationCollector()
    assert collector.control.id == "secrets_rotation"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "secrets_rotation"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
