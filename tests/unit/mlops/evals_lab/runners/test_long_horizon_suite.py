"""Unit tests for long-horizon 30-100 step suite with compaction and resume."""

from __future__ import annotations

from packages.mlops.evals_lab.runners.long_horizon_suite import (
    HorizonState,
    LongHorizonSuite,
    LongHorizonTask,
)


def test_long_horizon_compaction_and_resume() -> None:
    task = LongHorizonTask(
        task_id="lh-40",
        total_steps=40,
        checkpoint_step=20,
        required_memory_keys=("goal", "artifact_id"),
    )

    def step_fn(step: int, state: HorizonState) -> HorizonState:
        facts = dict(state.facts)
        if step == 1:
            facts["goal"] = "build-report"
        if step == 30:
            facts["artifact_id"] = "art-99"
        return HorizonState(
            step=step,
            facts=facts,
            compacted_summary=state.compacted_summary,
        )

    def compact_fn(state: HorizonState) -> HorizonState:
        summary = f"Compacted at step {state.step} with keys={sorted(state.facts)}"
        return HorizonState(
            step=state.step, facts=dict(state.facts), compacted_summary=summary
        )

    suite = LongHorizonSuite()
    result = suite.run_task(task, step_fn, compact_fn)

    assert result.passed is True
    assert result.completed_steps == 40
    assert result.compaction_triggered is True
    assert result.resumed_cleanly is True
    assert result.retained_memory_keys == ("goal", "artifact_id")
