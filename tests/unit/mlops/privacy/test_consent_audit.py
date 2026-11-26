"""Unit tests for ConsentAuditor flagging revoked rows for deletion."""

from __future__ import annotations

from packages.contracts.mlops import ConsentScope
from packages.mlops.privacy.consent_audit import ConsentAuditor, TrainingRowConsent


def test_revoked_consent_rows_flagged_for_deletion() -> None:
    auditor = ConsentAuditor()
    rows = (
        TrainingRowConsent("r1", "t1", "owner-1", ConsentScope.training_redacted),
        TrainingRowConsent("r2", "t2", "owner-2", ConsentScope.training_redacted),
        TrainingRowConsent("r3", "t3", "owner-3", ConsentScope.eval_only),
    )
    report = auditor.audit(rows, revoked_owners=frozenset({"owner-2"}))
    assert report.valid_row_ids == ("r1",)
    assert report.flagged_for_deletion == ("r2", "r3")
    assert report.revoked_trajectory_ids == ("t2", "t3")
