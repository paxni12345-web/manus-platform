"""Tests for canary honeytoken file detection."""

from __future__ import annotations

from packages.sandbox.ext2.security.canary_files import CanaryRegistry, CanarySpec


def test_reading_canary_file_triggers_alert() -> None:
    registry = CanaryRegistry()
    registry.plant(
        CanarySpec(
            canary_id="can-1",
            sandbox_id="sbx-1",
            kind="file",
            target="/root/.aws/credentials",
            marker="AKIA_HONEYTOKEN_MARKER",
        )
    )

    assert registry.inspect_read("sbx-1", "/workspace/app.py") is None
    alert = registry.inspect_read(
        "sbx-1",
        "/root/.aws/credentials",
        accessor="cat",
    )
    assert alert is not None
    assert alert.canary_id == "can-1"
    assert len(registry.alerts("sbx-1")) == 1
