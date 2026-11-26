"""Unit tests for GUI action audit logger."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.safety.audit import GuiAuditLogger


def test_audit_logger_rejects_unmasked_screenshots() -> None:
    logger = GuiAuditLogger(retention_days=7)
    action = GuiActionSpec(kind=GuiActionKind.click, x=10, y=20)

    with pytest.raises(ValueError, match="unmasked screenshot"):
        logger.log_step(
            "sess-1",
            0,
            action,
            ok=True,
            masked_screenshot_key="s3://raw/unmasked.png",
            masked=False,
        )
    assert logger.get_entries("sess-1") == ()


def test_audit_logger_stores_masked_steps_and_prunes_retention() -> None:
    logger = GuiAuditLogger(retention_days=7)
    action = GuiActionSpec(kind=GuiActionKind.type, text="hello")
    now = utc_now()

    logger.log_step(
        "sess-1",
        0,
        action,
        ok=True,
        masked_screenshot_key="s3://masked/0.png",
        masked=True,
        created_at=now - timedelta(days=10),
    )
    logger.log_step(
        "sess-1",
        1,
        action,
        ok=True,
        masked_screenshot_key="s3://masked/1.png",
        masked=True,
        created_at=now,
    )

    pruned = logger.prune_expired(now=now)
    assert pruned == 1
    records = logger.to_step_records("sess-1")
    assert len(records) == 1
    assert records[0].step_index == 1
