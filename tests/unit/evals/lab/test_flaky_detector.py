"""Unit tests for evals/lab/flaky_detector.py stability and quarantine."""

from __future__ import annotations

from evals.lab.flaky_detector import detect_flaky


async def test_stable_tasks_are_not_flagged_flaky() -> None:
    async def trial(task_id: str, idx: int) -> bool:
        if task_id == "stable_pass":
            return True
        if task_id == "stable_fail":
            return False
        return idx % 2 == 0

    summary = await detect_flaky(
        ["stable_pass", "stable_fail", "wobbly"],
        trial,
        runs=4,
    )
    assert summary.flaky_tasks == ["wobbly"]
    assert summary.quarantined_tasks == ["wobbly"]
    by_id = {t.task_id: t for t in summary.tasks}
    assert by_id["stable_pass"].flaky is False
    assert by_id["stable_pass"].quarantined is False
    assert by_id["stable_fail"].flaky is False
    assert by_id["wobbly"].pass_rate == 0.5
