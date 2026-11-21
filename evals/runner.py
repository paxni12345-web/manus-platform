"""Evaluation runner loading evals/config.yaml + tasks/*.yaml and grading runs.

Callers: Developer/CI CLI (`python -m evals.runner`), unit tests.
Constraints: Strictly offline in mock/replay modes; <250 LOC; enforces Cost Guard.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import shutil
import tempfile
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import yaml

import evals.report as _rep
from evals.grader_base import (  # noqa: F401
    EvalTargetContext,
    EvalTaskSpec,
    GraderRegistry,
    create_default_grader_registry,
)
from packages.agent_core import AgentRuntime
from packages.contracts.task import TaskBudget, TaskMode
from packages.llm import MockProvider, ReplayProvider, get_provider

EvalMode = Literal["mock", "replay", "live"]
TaskExecutor = Callable[[EvalTaskSpec, Path, str], Awaitable[EvalTargetContext]]


def load_eval_config(path: Path) -> dict[str, Any]:
    """Load `evals/config.yaml`, returning an empty dict if missing."""
    raw = (yaml.safe_load(path.read_text("utf-8")) or {}) if path.is_file() else {}
    if not isinstance(raw, Mapping):
        raise ValueError(f"Config {path} must decode to a mapping")
    return dict(raw)


def _matches(s: EvalTaskSpec, stem: str, tid: str, suite: str | None, q: str) -> bool:
    if tid and s.id.lower() != tid and not stem.lower().startswith(tid):
        return False
    if suite and suite != "all" and s.category.lower() != suite.lower():
        return False
    return not q or q in f"{s.id} {s.title} {s.category}".lower()


_EXT_GRADER_MODS = (
    "json_schema_check docx_check xlsx_check citation_check no_tool_called "
    "approval_check sql_result_check latency_check thai_check policy_check"
).split()


def _register_ext_graders(reg: GraderRegistry) -> GraderRegistry:
    for mod in _EXT_GRADER_MODS:
        if mod not in reg.types():
            cls = "".join(w.capitalize() for w in mod.split("_")) + "Grader"
            try:
                reg.register(
                    getattr(importlib.import_module(f"evals.graders.{mod}"), cls)()
                )
            except ImportError:
                continue
    return reg


def load_eval_tasks(
    tasks_dir: Path,
    *,
    task_id: str | None = None,
    filter_text: str | None = None,
    suite: str | None = None,
    include_ext: bool = False,
) -> list[EvalTaskSpec]:
    """Load and optionally filter `T*.yaml` (and `E*.yaml` for ext/suites) tasks."""
    tid, q = (task_id or "").lower(), (filter_text or "").lower()
    sfile = tasks_dir.parent / "suites" / f"{suite}.yaml" if suite else None
    raw_s = (
        yaml.safe_load(sfile.read_text("utf-8"))
        if include_ext and sfile and sfile.is_file()
        else None
    )
    suite_ids = (
        {str(x).lower() for x in raw_s["tasks"]}
        if isinstance(raw_s, Mapping) and isinstance(raw_s.get("tasks"), list)
        else None
    )
    paths = sorted(tasks_dir.glob("T*.yaml"))
    if include_ext or suite_ids is not None or tid.startswith("e"):
        paths = [*paths, *sorted(tasks_dir.glob("E*.yaml"))]
    specs = [
        (st, EvalTaskSpec.model_validate(r))
        for st, r in (
            (p.stem, yaml.safe_load(p.read_text("utf-8")) or {}) for p in paths
        )
    ]
    if suite_ids is not None:
        return [
            s
            for st, s in specs
            if s.id.lower() in suite_ids and _matches(s, st, tid, None, q)
        ]
    return [s for st, s in specs if _matches(s, st, tid, suite, q)]


def prepare_task_workspace(
    task: EvalTaskSpec, workspace_dir: Path, *, repo_root: Path
) -> None:
    """Copy configured task fixture files/directories into the task workspace."""
    workspace_dir.mkdir(parents=True, exist_ok=True)
    for item in task.fixtures.get("files") or ():
        if not isinstance(item, Mapping):
            continue
        srel = str(item.get("src", "")).strip()
        drel = str(item.get("dest", "")).strip().removeprefix("/workspace/").lstrip("/")
        if srel and drel and (src := (repo_root / srel).resolve()).exists():
            dst = (workspace_dir / drel).resolve()
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)


def _select_provider(
    task: EvalTaskSpec, mode: EvalMode, repo_root: Path, cdir: Path | None
) -> Any:
    if mode == "replay":
        root = cdir or (repo_root / "tests" / "fixtures" / "cassettes")
        if (cpath := root / f"{task.id}.yaml").is_file():
            return ReplayProvider.from_yaml(cpath)
    script = task.fixtures.get("llm_script")
    if isinstance(script, str) and script.strip():
        if (spath := (repo_root / script.strip()).resolve()).is_file():
            return MockProvider.from_yaml(spath)
    return (
        get_provider("anthropic")
        if mode == "live"
        else MockProvider([f"Completed {task.id} in {mode} mode."])
    )


async def default_execute_task(
    task: EvalTaskSpec,
    workspace_dir: Path,
    mode: EvalMode,
    *,
    repo_root: Path,
    cassettes_dir: Path | None = None,
) -> EvalTargetContext:
    """Execute one EvalTaskSpec via AgentRuntime in mock, replay, or live mode."""
    t0, b = time.perf_counter(), task.budget
    rt = AgentRuntime(
        workspace_root=workspace_dir,
        llm_provider=_select_provider(task, mode, repo_root, cassettes_dir),
    )
    budget = TaskBudget(
        max_usd=Decimal(str(b.get("max_usd", task.max_cost_usd))),
        max_steps=int(b.get("max_steps", 40)),
        max_seconds=int(b.get("max_seconds", task.timeout_s)),
    )
    tmode = TaskMode.deep if task.mode == "deep" else TaskMode.fast
    res = await rt.run_task(task.prompt, mode=tmode, budget=budget, task_id=task.id)
    evs = tuple(
        {"type": e.type, "payload": getattr(e, "payload", {})}
        for e in rt.list_events(task.id)
    )
    ok_j = json.dumps({"passed": True, "score": 1.0, "notes": "offline mock judge"})
    kw: dict[str, Any] = {"task_id": task.id, "workspace_dir": workspace_dir}
    kw |= {"final_summary": res.summary, "events": evs, "repo_root": repo_root}
    kw |= {"spent_usd": float(res.spent_usd), "max_cost_usd": float(task.max_cost_usd)}
    kw |= {"steps": res.steps_executed, "status": str(res.status.value)}
    kw["elapsed_seconds"] = round(time.perf_counter() - t0, 4)
    kw["extra"] = {"llm_provider": MockProvider([ok_j])} if mode != "live" else {}
    return EvalTargetContext.model_validate(kw)


class EvalRunner:
    """Orchestrates loading tasks, running runtime/executor, grading, and reporting."""

    def __init__(
        self,
        *,
        config_path: Path = Path("evals/config.yaml"),
        tasks_dir: Path = Path("evals/tasks"),
        repo_root: Path | None = None,
        registry: GraderRegistry | None = None,
        executor: TaskExecutor | None = None,
        cassettes_dir: Path | None = None,
    ) -> None:
        root = (repo_root or Path.cwd()).resolve()
        self.repo_root = root
        self.config_path = (
            config_path if config_path.is_absolute() else root / config_path
        )
        self.tasks_dir = tasks_dir if tasks_dir.is_absolute() else root / tasks_dir
        self.config = load_eval_config(self.config_path)
        self.registry = registry or _register_ext_graders(
            create_default_grader_registry()
        )
        self.executor, self.cassettes_dir = executor, cassettes_dir

    async def run_task(
        self, task: EvalTaskSpec, *, mode: EvalMode = "mock"
    ) -> _rep.TaskEvalResult:
        """Prepare workspace, execute one task, and run all configured graders."""
        meta: dict[str, Any] = {"task_id": task.id, "title": task.title}
        meta |= {"category": task.category, "mode": mode}
        with tempfile.TemporaryDirectory(prefix=f"eval_{task.id}_") as tmp:
            wdir = Path(tmp)
            prepare_task_workspace(task, wdir, repo_root=self.repo_root)
            try:
                ex, rr = self.executor, self.repo_root
                coro = (
                    ex(task, wdir, mode)
                    if ex
                    else default_execute_task(
                        task, wdir, mode, repo_root=rr, cassettes_dir=self.cassettes_dir
                    )
                )
                ctx = await coro
                grades = await self.registry.grade_all(ctx, task.graders)
                ok = all(g.passed for g in grades) if grades else True
                n = len(grades)
                avg = round(sum(g.score for g in grades) / n, 4) if n else 1.0
                meta |= {"passed": ok, "score": avg, "status": ctx.status}
                meta |= {"spent_usd": ctx.spent_usd, "steps": ctx.steps}
                meta |= {"elapsed_seconds": ctx.elapsed_seconds}
                meta["grader_results"] = grades
                return _rep.TaskEvalResult.model_validate(meta)
            except Exception as exc:
                return _rep.TaskEvalResult(
                    **meta, passed=False, score=0.0, status="failed", error=str(exc)
                )

    async def run_suite(
        self,
        *,
        mode: EvalMode = "mock",
        task_id: str | None = None,
        filter_text: str | None = None,
        suite: str | None = None,
        baseline: Mapping[str, Any] | None = None,
    ) -> _rep.EvalRunReport:
        """Execute all matching tasks and assemble an EvalRunReport."""
        tasks = load_eval_tasks(
            self.tasks_dir, task_id=task_id, filter_text=filter_text, suite=suite
        )
        results = [await self.run_task(t, mode=mode) for t in tasks]
        return _rep.build_eval_report(
            results, mode=mode, config=self.config, baseline=baseline
        )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `python -m evals.runner`."""
    p = argparse.ArgumentParser(description="Run Manus evaluation suite.")
    p.add_argument("--config", type=Path, default=Path("evals/config.yaml"))
    p.add_argument("--tasks-dir", type=Path, default=Path("evals/tasks"))
    p.add_argument("--mode", choices=("mock", "replay", "live"), default="mock")
    p.add_argument("--suite", default="all")
    for flag in ("--task", "--filter"):
        p.add_argument(flag, default=None)
    for flag in ("--output", "--markdown-out", "--baseline"):
        p.add_argument(flag, type=Path, default=None)
    a = p.parse_args(list(argv) if argv is not None else None)
    bpath = a.baseline
    base = json.loads(bpath.read_text("utf-8")) if bpath and bpath.is_file() else None
    kw: dict[str, Any] = {"mode": a.mode, "task_id": a.task, "filter_text": a.filter}
    kw |= {"suite": a.suite, "baseline": base}
    runner = EvalRunner(config_path=a.config, tasks_dir=a.tasks_dir)
    rep = asyncio.run(runner.run_suite(**kw))
    if a.output:
        _rep.write_json_report(rep, a.output)
    if a.markdown_out:
        _rep.write_markdown_report(rep, a.markdown_out)
    print(f"eval mode={rep.mode} passed={rep.passed_tasks}/{rep.total_tasks}")
    return 0 if rep.gate_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
