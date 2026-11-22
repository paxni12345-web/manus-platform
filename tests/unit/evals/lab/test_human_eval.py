"""Unit tests for evals/lab/human_eval.py blind pairwise queue."""

from __future__ import annotations

from evals.lab.human_eval import HumanEvalQueue


def test_rater_view_hides_model_identities() -> None:
    queue = HumanEvalQueue(seed=7)
    view = queue.enqueue(
        pair_id="p1",
        task_id="T01",
        prompt="Summarize the quarterly report.",
        model_left="secret-alpha-model",
        response_left="Alpha summary",
        model_right="secret-beta-model",
        response_right="Beta summary",
    )

    dumped = view.model_dump_json()
    assert "secret-alpha-model" not in dumped
    assert "secret-beta-model" not in dumped
    assert set(view.model_dump()) == {
        "pair_id",
        "task_id",
        "prompt",
        "option_a",
        "option_b",
    }

    fetched = queue.get_blind_view("p1")
    assert fetched == view

    vote = queue.submit_vote("p1", "rater-1", "A")
    assert vote.winner_model in {"secret-alpha-model", "secret-beta-model"}
    assert sum(queue.tally().values()) == 1
