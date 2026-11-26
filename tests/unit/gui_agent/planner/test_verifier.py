"""Unit tests for ActionVerifier tri-state outcomes."""

from __future__ import annotations

from packages.contracts.gui import GuiActionOutcome
from packages.gui_agent.planner.verifier import (
    ActionVerifier,
    VerifyExpectation,
    VerifyStatus,
)


def test_verifier_distinguishes_succeeded_failed_and_uncertain() -> None:
    verifier = ActionVerifier()

    ok_res = verifier.verify(
        before_hash="h1",
        after_hash="h2",
        outcome=GuiActionOutcome(ok=True),
        after_ocr="File saved successfully",
        expectation=VerifyExpectation(expected_ocr_substrings=("saved",)),
    )
    assert ok_res.status == VerifyStatus.succeeded

    fail_res = verifier.verify(
        before_hash="h1",
        after_hash="h1",
        outcome=GuiActionOutcome(ok=True),
        after_ocr="Ready",
        expectation=VerifyExpectation(expected_ocr_substrings=("saved",)),
    )
    assert fail_res.status == VerifyStatus.failed

    uncertain_res = verifier.verify(
        before_hash="h1",
        after_hash="h1",
        outcome=GuiActionOutcome(ok=True),
        after_ocr="Ready",
        expectation=VerifyExpectation(expect_screen_change=True),
    )
    assert uncertain_res.status == VerifyStatus.uncertain
