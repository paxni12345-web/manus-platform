"""Unit tests for run_selector verifying verifier and DLP/legal-hold gates."""

from __future__ import annotations

from packages.agent_core.learning.ext2.consent import ConsentManager
from packages.agent_core.learning.ext2.run_selector import (
    RunCandidate,
    select_eligible_runs,
)


def test_run_selector_rejects_unverified_and_flagged_runs() -> None:
    consent = ConsentManager()
    consent.set_policy("u1", enabled=True)

    runs = [
        RunCandidate(
            task_id="t_ok",
            owner_id="u1",
            status="completed",
            verifier_passed=True,
        ),
        RunCandidate(
            task_id="t_unverified",
            owner_id="u1",
            status="completed",
            verifier_passed=False,
        ),
        RunCandidate(
            task_id="t_failed",
            owner_id="u1",
            status="failed",
            verifier_passed=True,
        ),
        RunCandidate(
            task_id="t_dlp",
            owner_id="u1",
            status="completed",
            verifier_passed=True,
            dlp_flagged=True,
        ),
        RunCandidate(
            task_id="t_hold",
            owner_id="u1",
            status="completed",
            verifier_passed=True,
            legal_hold=True,
        ),
        RunCandidate(
            task_id="t_no_consent",
            owner_id="u2",
            status="completed",
            verifier_passed=True,
        ),
    ]

    selected = select_eligible_runs(runs, consent=consent)
    assert [r.task_id for r in selected] == ["t_ok"]
