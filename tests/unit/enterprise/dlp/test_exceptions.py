"""Unit tests for DLP exceptions and expiration enforcement."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.enterprise import (
    DlpAction,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.enterprise.dlp.engine import DlpEngine
from packages.enterprise.dlp.exceptions import DlpException, ExceptionRegistry


def test_expired_exception_has_no_effect() -> None:
    now = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
    registry = ExceptionRegistry()
    registry.grant(
        DlpException(
            exception_id="exc_1",
            org_id="org_1",
            category="pii_email",
            approver_id="admin_1",
            reason="Approved temporary test",
            expires_at=now + timedelta(hours=1),
            user_id="user_1",
        )
    )

    engine = DlpEngine(exceptions=registry)
    policy = DlpPolicy(
        org_id="org_1",
        rules=[
            DlpRule(
                rule_id="r_email",
                category="pii_email",
                scan_point=DlpScanPoint.user_prompt,
                action=DlpAction.block,
            )
        ],
    )

    active_res = engine.scan(
        "send to test@example.com",
        policy,
        DlpScanPoint.user_prompt,
        user_id="user_1",
        now=now,
    )
    assert active_res.outcome.blocked is False
    assert len(active_res.findings) == 0

    expired_res = engine.scan(
        "send to test@example.com",
        policy,
        DlpScanPoint.user_prompt,
        user_id="user_1",
        now=now + timedelta(hours=2),
    )
    assert expired_res.outcome.blocked is True
    assert len(expired_res.findings) == 1
