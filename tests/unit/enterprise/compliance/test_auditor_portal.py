"""Unit tests for read-only AuditorPortal and token TTL enforcement."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.enterprise.compliance.auditor_portal import (
    AuditorAccessError,
    AuditorPortal,
)
from packages.enterprise.compliance.controls_registry import ControlsRegistry
from packages.enterprise.compliance.evidence_runner import EvidenceRunner


def test_expired_auditor_token_cannot_access_portal() -> None:
    registry = ControlsRegistry.discover()
    runner = EvidenceRunner(registry)
    runner.run_all("org_1")

    portal = AuditorPortal(registry, runner.ledger)
    issued_at = datetime(2026, 11, 26, 8, 0, tzinfo=UTC)
    tok = portal.issue_token(
        org_id="org_1",
        auditor_id="ext_auditor_1",
        ttl_hours=4,
        framework="SOC2",
        now=issued_at,
    )

    report = portal.view_report(tok.token, now=issued_at + timedelta(hours=2))
    assert len(report.rows) == 25
    evidence = portal.view_evidence(tok.token, now=issued_at + timedelta(hours=2))
    assert len(evidence) == 25

    with pytest.raises(AuditorAccessError):
        portal.view_report(tok.token, now=issued_at + timedelta(hours=5))

    with pytest.raises(AuditorAccessError):
        portal.view_evidence(tok.token, now=issued_at + timedelta(hours=5))
