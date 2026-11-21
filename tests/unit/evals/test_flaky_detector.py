"""Unit tests for evals/flaky_detector.py."""

from __future__ import annotations

from pathlib import Path

from evals.flaky_detector import detect_flaky_tasks
from evals.grader_base import EvalTargetContext, EvalTaskSpec

_REPO_ROOT = Path(__file__).resolve().parents[3]


async def test_flaky_detector_flags_non_deterministic_task(tmp_path: Path) -> None:
    """Flags alternating pass/fail tasks while leaving stable tasks unflagged."""
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    (tasks_dir / "T01_stable.yaml").write_text(
        "id: T01\ntitle: Stable\ncategory: coding\nprompt: s\n"
        "graders:\n  - type: contains_text\n    params: {patterns: ['ok']}\n",
        encoding="utf-8",
    )
    (tasks_dir / "T02_flaky.yaml").write_text(
        "id: T02\ntitle: Flaky\ncategory: coding\nprompt: f\n"
        "graders:\n  - type: contains_text\n    params: {patterns: ['ok']}\n",
        encoding="utf-8",
    )

    calls = {"T02": 0}

    async def _exec(task: EvalTaskSpec, wdir: Path, mode: str) -> EvalTargetContext:
        if task.id == "T02":
            calls["T02"] += 1
            summary = "ok" if calls["T02"] % 2 == 1 else "nope"
        else:
            summary = "ok"
        return EvalTargetContext(
            task_id=task.id, workspace_dir=wdir, final_summary=summary
        )

    rep = await detect_flaky_tasks(
        runs=3,
        tasks_dir=tasks_dir,
        config_path=_REPO_ROOT / "evals" / "config.yaml",
        repo_root=_REPO_ROOT,
        executor=_exec,
    )
    assert rep.flaky_tasks == ["T02"]
    by_id = {t.task_id: t for t in rep.tasks}
    assert by_id["T01"].flaky is False
    assert by_id["T01"].pass_rate == 1.0
    assert by_id["T02"].flaky is True
    assert by_id["T02"].passes == 2
