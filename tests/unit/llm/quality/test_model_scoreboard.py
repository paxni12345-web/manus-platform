"""Unit tests for ModelScoreboard."""

from __future__ import annotations

from packages.llm.quality.model_scoreboard import ModelScoreboard


def test_scoreboard_updates_and_ranks_after_evals() -> None:
    board = ModelScoreboard()
    board.record_eval(
        model_id="m-fast",
        task_type="extract",
        score=0.70,
        passed=True,
        latency_ms=120.0,
    )
    board.record_eval(
        model_id="m-fast",
        task_type="extract",
        score=0.80,
        passed=True,
        latency_ms=100.0,
    )
    board.record_eval(
        model_id="m-strong",
        task_type="extract",
        score=0.95,
        passed=True,
        latency_ms=400.0,
    )

    entry = board.get_entry("m-fast", "extract")
    assert entry is not None
    assert entry.sample_count == 2
    assert abs(entry.avg_score - 0.75) < 1e-9

    ranked = board.top_models("extract")
    assert [e.model_id for e in ranked] == ["m-strong", "m-fast"]
