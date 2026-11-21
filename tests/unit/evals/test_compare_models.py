"""Unit tests for evals/compare_models.py."""

from __future__ import annotations

from pathlib import Path

from evals.compare_models import compare_models, format_comparison_markdown
from evals.grader_base import EvalTargetContext, EvalTaskSpec
from evals.runner import TaskExecutor

_REPO_ROOT = Path(__file__).resolve().parents[3]


async def test_compare_models_produces_accurate_table(tmp_path: Path) -> None:
    """Compares two mock model executors and verifies pass rate, cost, and Markdown."""
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    (tasks_dir / "T01_a.yaml").write_text(
        "id: T01\ntitle: A\ncategory: coding\nprompt: a\n"
        "graders:\n  - type: contains_text\n    params: {patterns: ['ok']}\n",
        encoding="utf-8",
    )

    def make_exec(model: str) -> TaskExecutor:
        async def _exec(task: EvalTaskSpec, wdir: Path, mode: str) -> EvalTargetContext:
            return EvalTargetContext(
                task_id=task.id,
                workspace_dir=wdir,
                final_summary="ok" if model == "model-a" else "fail",
                spent_usd=0.05 if model == "model-a" else 0.10,
                elapsed_seconds=1.0,
            )

        return _exec

    comp = await compare_models(
        ["model-a", "model-b"],
        suite="all",
        mode="mock",
        config_path=_REPO_ROOT / "evals" / "config.yaml",
        tasks_dir=tasks_dir,
        repo_root=_REPO_ROOT,
        executor_factory=make_exec,
    )
    assert len(comp.summaries) == 2
    assert comp.summaries[0].pass_rate == 1.0
    assert comp.summaries[1].pass_rate == 0.0
    md = format_comparison_markdown(comp)
    assert "model-a" in md and "100.0%" in md
    assert "model-b" in md and "0.0%" in md
