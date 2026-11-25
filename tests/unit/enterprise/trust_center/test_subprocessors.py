"""Unit tests for subprocessor registry and change notifications."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.enterprise.trust_center import (
    Subprocessor,
    SubprocessorChangeNotice,
    SubprocessorRegistry,
)


def test_add_and_remove_subprocessor_notifies_all_subscribers() -> None:
    delivered: list[SubprocessorChangeNotice] = []
    registry = SubprocessorRegistry(notify_hook=delivered.append)
    registry.subscribe("security@acme.com")
    registry.subscribe("dpo@acme.com")

    t0 = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
    sp = Subprocessor(
        subprocessor_id="sp-1",
        name="CloudStorageCorp",
        purpose="Encrypted artifact backup",
        region="eu-west-1",
        data_categories=("backups",),
        added_at=t0,
    )

    add_notice = registry.add_subprocessor(sp, now=t0)
    assert add_notice.action == "added"
    assert add_notice.notified_subscribers == ("security@acme.com", "dpo@acme.com")
    assert len(registry.list_active()) == 1

    rm_notice = registry.remove_subprocessor("sp-1", now=t0)
    assert rm_notice.action == "removed"
    assert rm_notice.notified_subscribers == ("security@acme.com", "dpo@acme.com")
    assert len(registry.list_active()) == 0
    assert len(delivered) == 2
