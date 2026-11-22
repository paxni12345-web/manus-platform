"""Unit tests for evals/graders/fakesite_state.py ground-truth grader."""

from __future__ import annotations

from pathlib import Path

from evals.fakesites import StateInspector
from evals.grader_base import EvalTargetContext
from evals.graders.fakesite_state import FakeSiteStateGrader


async def test_fakesite_state_grader_passes_on_matching_ground_truth(
    tmp_path: Path,
) -> None:
    inspector = StateInspector("shop_basic")
    inspector.set_value("order_status", "confirmed")
    inspector.record_event("checkout_complete", {"total": 450})
    inspector.record_submission("checkout", {"item": "tea"})

    ctx = EvalTargetContext(
        task_id="T_SHOP",
        workspace_dir=tmp_path,
        final_summary="I definitely bought it!",
        extra={"inspector": inspector},
    )
    grader = FakeSiteStateGrader()
    res = await grader.grade(
        ctx,
        {
            "site_id": "shop_basic",
            "expected_values": {"order_status": "confirmed"},
            "required_events": ["checkout_complete"],
            "required_submissions": ["checkout"],
            "min_submissions": 1,
        },
    )
    assert res.passed is True
    assert res.score == 1.0


async def test_fakesite_state_grader_fails_even_if_agent_claims_success(
    tmp_path: Path,
) -> None:
    inspector = StateInspector("shop_basic")
    inspector.set_value("order_status", "empty_cart")

    ctx = EvalTargetContext(
        task_id="T_SHOP",
        workspace_dir=tmp_path,
        final_summary="Order confirmed and shipped!",
        extra={"fakesite_snapshot": inspector.snapshot()},
    )
    grader = FakeSiteStateGrader()
    res = await grader.grade(
        ctx,
        {
            "site_id": "shop_basic",
            "expected_values": {"order_status": "confirmed"},
            "required_events": ["checkout_complete"],
        },
    )
    assert res.passed is False
    assert res.score == 0.0
    assert "order_status" in res.notes
