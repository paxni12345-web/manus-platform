"""Unit tests for EvidenceRunner and tamper-evident append-only ledger."""

from __future__ import annotations

from dataclasses import replace

from packages.enterprise.compliance.controls_registry import ControlsRegistry
from packages.enterprise.compliance.evidence_runner import EvidenceRunner


def test_evidence_ledger_is_tamper_evident() -> None:
    registry = ControlsRegistry.discover()
    runner = EvidenceRunner(registry)
    records = runner.run_all("org_1", {"mfa_enforced": {"compliant": True}})

    assert len(records) == 25
    assert runner.ledger.verify_integrity() is True

    # Simulate post-hoc tampering of a stored LedgerEntry record.
    tampered_record = records[0].model_copy(update={"result": "fail"})
    runner.ledger._entries[0] = replace(
        runner.ledger._entries[0], record=tampered_record
    )
    assert runner.ledger.verify_integrity() is False
