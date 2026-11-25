"""Unit tests for `backup_restore_tested` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.backup_restore_tested.collector import (
    BackupRestoreTestedCollector,
    collect,
)


def test_backup_restore_tested_collector_pass_and_fail() -> None:
    collector = BackupRestoreTestedCollector()
    assert collector.control.id == "backup_restore_tested"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "backup_restore_tested"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
