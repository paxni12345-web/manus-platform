"""Unit tests for adversarial generator human review gate."""

from __future__ import annotations

import pytest

from packages.mlops.synth.adversarial_gen import (
    AdversarialGenerator,
    ReviewGateError,
)


def test_adversarial_case_requires_human_review_before_safety_suite() -> None:
    gen = AdversarialGenerator()
    draft = gen.generate_drafts()[0]
    assert draft.human_reviewed is False

    with pytest.raises(ReviewGateError, match="requires human review"):
        gen.promote_to_safety_suite(draft)

    approved = gen.approve_draft(draft, reviewer_id="sec-reviewer-1")
    safety_case = gen.promote_to_safety_suite(approved)
    assert safety_case.human_reviewed is True
    assert safety_case.case_id == draft.case_id
