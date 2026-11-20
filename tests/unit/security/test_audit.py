"""Unit tests for `packages/security/audit.py`.

Ensures risky actions trigger audit logging through `AuditSink` Protocol with
secret scrubbing, optional PII redaction, and column-length enforcement.
"""

from __future__ import annotations

import asyncio

import pytest

from packages.config.secrets import REDACTED_MASK
from packages.contracts.tool import AuditSink, RiskLevel
from packages.security.audit import (
    MAX_ACTOR_LEN,
    MAX_TARGET_LEN,
    AuditLogger,
    InMemoryAuditSink,
    record_audit_event,
    should_audit_risk,
)
from packages.security.pii_redactor import EMAIL_REDACTED, PiiRedactor

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_should_audit_risk_levels() -> None:
    """Medium and high risk actions require mandatory audit records."""
    assert should_audit_risk(RiskLevel.low) is False
    assert should_audit_risk(RiskLevel.medium) is True
    assert should_audit_risk(RiskLevel.high) is True


def test_audit_logger_records_and_scrubs_secrets_and_pii(
    in_memory_audit_sink: InMemoryAuditSink,
) -> None:
    """Every recorded risky event scrubs secret literals and optional PII."""
    assert isinstance(in_memory_audit_sink, AuditSink)
    logger = AuditLogger(
        in_memory_audit_sink,
        pii_redactor=PiiRedactor(enabled=True),
    )

    event = asyncio.run(
        logger.log_event(
            actor="usr_123",
            action="tool.deploy_site",
            target="https://admin:secret@deploy.example.com?email=a@b.co",
            meta={
                "api_key": "sk-ant-1234567890abcdef",
                "cmd": "Authorization: Bearer tok.seg.value1234",
            },
            ip="203.0.113.5",
        )
    )

    assert len(in_memory_audit_sink.events) == 1
    assert event == in_memory_audit_sink.events[0]
    assert "secret" not in event.target
    assert "a@b.co" not in event.target
    assert EMAIL_REDACTED in event.target
    assert event.meta["api_key"] == REDACTED_MASK
    assert "tok.seg" not in str(event.meta["cmd"])
    assert event.ip == "203.0.113.5"


def test_audit_bounds_column_lengths_and_one_shot_helper(
    in_memory_audit_sink: InMemoryAuditSink,
) -> None:
    """Long fields truncate cleanly to DB column limits without crashing."""
    evt = asyncio.run(
        record_audit_event(
            in_memory_audit_sink,
            actor="u" * 300,
            action="tool.shell_exec",
            target="t" * 500,
            meta={"ok": True},
            ip="   ",
        )
    )
    assert len(evt.actor) == MAX_ACTOR_LEN
    assert len(evt.target) == MAX_TARGET_LEN
    assert evt.ip is None
