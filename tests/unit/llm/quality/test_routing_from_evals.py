"""Unit tests for EvalRoutingUpdater."""

from __future__ import annotations

from packages.llm.quality.model_scoreboard import ModelScoreboard
from packages.llm.quality.routing_from_evals import EvalRoutingUpdater


def test_routing_does_not_change_without_threshold_and_approval() -> None:
    board = ModelScoreboard()
    for _ in range(5):
        board.record_eval(model_id="m-new", task_type="plan", score=0.95, passed=True)
        board.record_eval(model_id="m-old", task_type="plan", score=0.70, passed=True)

    updater = EvalRoutingUpdater(board, min_samples=10, min_improvement=0.05)
    updater.set_active_model("plan", "m-old")

    # Under-sampled: no proposal yet
    assert updater.propose("plan") is None
    assert updater.get_active_model("plan") == "m-old"

    # Reach min_samples=10
    for _ in range(5):
        board.record_eval(model_id="m-new", task_type="plan", score=0.95, passed=True)
        board.record_eval(model_id="m-old", task_type="plan", score=0.70, passed=True)

    proposal = updater.propose("plan")
    assert proposal is not None
    assert proposal.approved is False
    # Still not active until explicitly approved
    assert updater.get_active_model("plan") == "m-old"

    approved = updater.approve(proposal.proposal_id)
    assert approved.approved is True
    assert updater.get_active_model("plan") == "m-new"
