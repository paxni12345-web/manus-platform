"""Unit tests for evals/runner.py."""

from __future__ import annotations

import json
from pathlib import Path

from evals.grader_base import EvalTargetContext, EvalTaskSpec
from evals.runner import EvalRunner, load_eval_config, load_eval_tasks, main

_REPO_ROOT = Path(__file__).resolve().parents[3]


def test_load_eval_config_and_tasks_filtering() -> None:
    """Loads repo evals/config.yaml and filters T01..T25 cleanly."""
    cfg = load_eval_config(_REPO_ROOT / "evals" / "config.yaml")
    assert cfg["cost_guard"]["max_avg_cost_per_task_usd"] == 1.0

    all_tasks = load_eval_tasks(_REPO_ROOT / "evals" / "tasks")
    assert len(all_tasks) == 25

    t01_only = load_eval_tasks(_REPO_ROOT / "evals" / "tasks", task_id="T01")
    assert [t.id for t in t01_only] == ["T01"]

    sec_only = load_eval_tasks(_REPO_ROOT / "evals" / "tasks", suite="security")
    assert {t.id for t in sec_only} == {"T13", "T14"}


async def test_eval_runner_executes_task_and_grades_workspace(tmp_path: Path) -> None:
    """Runs fixture copy, executor, and graders end-to-end offline."""
    root = _REPO_ROOT

    async def fake_exec(task: EvalTaskSpec, wdir: Path, mode: str) -> EvalTargetContext:
        assert mode == "mock"
        primes = [str(n) for n in range(2, 10)]
        (wdir / "primes.txt").write_text("\n".join(primes) + "\n", encoding="utf-8")
        return EvalTargetContext(
            task_id=task.id,
            workspace_dir=wdir,
            final_summary="Generated sample primes",
            spent_usd=0.03,
            max_cost_usd=task.max_cost_usd,
            steps=3,
            elapsed_seconds=0.1,
        )

    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    (tasks_dir / "T01_sample.yaml").write_text(
        """id: T01
title: Sample primes
category: coding
prompt: Generate primes
max_cost_usd: 0.15
graders:
  - type: file_exists
    params: {path: primes.txt, non_empty: true}
  - type: contains_text
    params: {path: primes.txt, patterns: ["^2$", "^9$"], line_count: 8}
  - type: cost_check
    params: {max_usd: 0.15}
""",
        encoding="utf-8",
    )

    runner = EvalRunner(
        config_path=root / "evals" / "config.yaml",
        tasks_dir=tasks_dir,
        repo_root=root,
        executor=fake_exec,
    )
    report = await runner.run_suite(mode="mock")
    assert report.gate_passed is True
    assert report.passed_tasks == 1
    assert report.results[0].score == 1.0


def test_eval_runner_cli_mock_mode_single_task(tmp_path: Path) -> None:
    """Runs real AgentRuntime + MockProvider via CLI on a minimal task YAML."""
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    (tasks_dir / "T99_smoke.yaml").write_text(
        """id: T99
title: Smoke mock task
category: coding
prompt: Say done
max_cost_usd: 0.25
graders:
  - type: cost_check
    params: {max_usd: 0.25}
""",
        encoding="utf-8",
    )
    out_json = tmp_path / "out.json"
    out_md = tmp_path / "out.md"
    rc = main(
        [
            "--tasks-dir",
            str(tasks_dir),
            "--mode",
            "mock",
            "--output",
            str(out_json),
            "--markdown-out",
            str(out_md),
        ]
    )
    assert rc == 0
    assert json.loads(out_json.read_text("utf-8"))["passed_tasks"] == 1
    assert "PASS" in out_md.read_text("utf-8")
