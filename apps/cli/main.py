"""Developer CLI entrypoint for running autonomous agent tasks locally.

Callers: `agent run "<prompt>"` console script, `python -m apps.cli.main`, tests.
Constraints: Blocks prod/staging dev bypass; renders events via render.py; <250 LOC.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, TextIO

import yaml

import packages.agent_core as ac
import packages.contracts.llm as lc
from apps.cli.render import TerminalEventRenderer
from packages.config.settings import Settings
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskBudget, TaskMode, TaskStatus
from packages.llm import LLMProvider, MockProvider, ReplayProvider


class _LiveRenderEventRepo(ac.InMemoryEventRepo):
    """InMemoryEventRepo rendering each appended event to TerminalEventRenderer."""

    def __init__(self, renderer: TerminalEventRenderer | None = None) -> None:
        super().__init__()
        self._renderer = renderer

    async def append(
        self,
        *,
        task_id: str,
        event_type: EventType | str,
        payload: dict[str, Any],
        event_id: str | None = None,
        created_at: datetime | None = None,
    ) -> SimpleNamespace:
        row = await super().append(
            task_id=task_id,
            event_type=event_type,
            payload=payload,
            event_id=event_id,
            created_at=created_at,
        )
        if self._renderer is not None:
            self._renderer.render(vars(row) | {"ts": row.created_at})
        return row


def check_dev_mode_guard(
    *,
    app_env: str | None = None,
    dev_bypass: bool | None = None,
    settings: Settings | None = None,
) -> None:
    """Reject local CLI dev-bypass execution in production or staging."""
    raw = app_env or (settings.app_env if settings else None)
    env = (raw or os.environ.get("APP_ENV", "development")).lower()
    env_flag = os.environ.get("DEV_SINGLE_USER_BYPASS", "").strip().lower()
    cfg_bypass = settings.auth.dev_single_user_bypass if settings else False
    active = (
        dev_bypass
        if dev_bypass is not None
        else (cfg_bypass or env_flag in {"1", "true", "yes", "on"})
    )
    if env in {"production", "staging"} and active:
        raise PermissionError(
            f"DEV_SINGLE_USER_BYPASS is forbidden when APP_ENV={env!r}"
        )


def _load_script_provider(script_path: Path) -> LLMProvider:
    raw = yaml.safe_load(script_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "interactions" in raw:
        return ReplayProvider.from_yaml(script_path)
    return MockProvider.from_yaml(script_path)


def _mock_turn(text: str, name: str, args: dict[str, Any], cid: str) -> lc.LLMResponse:
    blks: list[lc.ContentBlock] = [
        lc.TextBlock(text=text),
        lc.ToolUseBlock(id=cid, name=name, input=args),
    ]
    return lc.LLMResponse(
        content=blks,
        stop_reason=lc.StopReason.tool_use,
        usage=lc.Usage(tokens_in=25, tokens_out=25),
        model="claude-sonnet-4-6",
    )


def _build_default_mock_provider(prompt: str) -> MockProvider:
    low = prompt.lower()
    if "prime" in low or "primes.txt" in low:
        w = {"path": "primes.txt", "content": "2, 3, 5, 7, 11, 13, 17, 19, 23, 29\n"}
        f = {
            "summary": "Saved primes to primes.txt.",
            "deliverables": [{"path": "primes.txt", "description": "Primes"}],
        }
        return MockProvider(
            [
                _mock_turn("Writing primes.", "file_write", w, "c1"),
                _mock_turn("Done.", "finish", f, "c2"),
            ]
        )
    fin = {"summary": f"Completed: {prompt[:80]}", "deliverables": []}
    return MockProvider([_mock_turn(f"Task: {prompt[:60]}", "finish", fin, "c1")])


def build_parser() -> argparse.ArgumentParser:
    """Build the `agent` CLI argument parser."""
    p = argparse.ArgumentParser(prog="agent", description="Run Manus tasks locally.")
    p.add_argument("args", nargs="*", help="Optional 'run' + task prompt.")
    p.add_argument("-p", "--prompt", help="Task prompt string.")
    p.add_argument(
        "-m", "--mode", choices=("fast", "deep", "mock", "replay"), default="fast"
    )
    p.add_argument("-b", "--budget", type=Decimal, default=Decimal("1.00"))
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("-s", "--script", type=Path, help="YAML script/cassette path.")
    p.add_argument("-w", "--workspace", type=Path, help="Workspace directory.")
    p.add_argument("--json", action="store_true", dest="json_output")
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--app-env", default=None)
    p.add_argument("--dev-bypass", action="store_true", default=None)
    return p


def _resolve_prompt(ns: argparse.Namespace) -> str:
    if ns.prompt and str(ns.prompt).strip():
        return str(ns.prompt).strip()
    pos = [str(a) for a in (ns.args or ()) if str(a).strip()]
    if pos and pos[0].lower() == "run":
        pos = pos[1:]
    if not pos:
        raise ValueError("A non-empty task prompt is required.")
    return " ".join(pos).strip()


def _write_json_result(
    out: TextIO, res: ac.LoopResult, repo: ac.InMemoryEventRepo
) -> None:
    evs = [{"seq": e.seq, "type": e.type, "payload": e.payload} for e in repo.events]
    data: dict[str, Any] = {
        "task_id": str(res.state.task_id),
        "status": res.status.value,
        "summary": res.summary,
        "steps_executed": res.steps_executed,
        "spent_usd": str(res.spent_usd),
        "deliverables": [d.path for d in res.deliverables],
        "events": evs,
    }
    out.write(json.dumps(data, ensure_ascii=False) + "\n")
    out.flush()


async def run_cli_async(
    argv: Sequence[str] | None = None,
    *,
    runtime: ac.AgentRuntime | None = None,
    llm_provider: LLMProvider | None = None,
    stream: TextIO | None = None,
    use_rich: bool = False,
) -> tuple[int, ac.LoopResult]:
    """Parse CLI arguments, execute the task asynchronously, and render output."""
    out = stream if stream is not None else sys.stdout
    ns = build_parser().parse_args(list(argv) if argv is not None else None)
    check_dev_mode_guard(app_env=ns.app_env, dev_bypass=ns.dev_bypass)
    prompt = _resolve_prompt(ns)
    tmode = TaskMode.deep if ns.mode == "deep" else TaskMode.fast
    budget = TaskBudget(max_usd=ns.budget, max_steps=ns.max_steps, max_seconds=1800)
    clr = not ns.no_color
    ren = (
        None
        if ns.json_output
        else TerminalEventRenderer(out, use_rich=use_rich, use_color=clr)
    )
    repo = _LiveRenderEventRepo(renderer=ren)
    fb = (
        _load_script_provider(ns.script)
        if ns.script
        else _build_default_mock_provider(prompt)
    )
    prov = llm_provider or fb
    no_rt = runtime is None or runtime.workspace_root is None
    tmp = (
        tempfile.TemporaryDirectory(prefix="manus_cli_")
        if (ns.workspace is None and no_rt)
        else None
    )
    try:
        rt_dir = runtime.workspace_root if runtime else None
        wdir = ns.workspace or rt_dir or (Path(tmp.name) if tmp else Path.cwd())
        kw: dict[str, Any] = {
            "llm_provider": prov,
            "emitter": ac.EventEmitter(event_repo=repo),
            "event_repo": repo,
        }
        rt = runtime or ac.AgentRuntime(workspace_root=wdir, mode=tmode, **kw)
        if runtime is not None and llm_provider is not None:
            rt.swap_llm_provider(llm_provider)
        res = await rt.run_task(prompt, mode=tmode, budget=budget, skip_planning=True)
        if ns.json_output:
            _write_json_result(out, res, rt.event_repo)
        ok = res.status in (TaskStatus.done, TaskStatus.waiting_user)
        return (0 if ok else 1), res
    finally:
        if tmp is not None:
            tmp.cleanup()


def main(
    argv: Sequence[str] | None = None,
    *,
    runtime: ac.AgentRuntime | None = None,
    llm_provider: LLMProvider | None = None,
    stream: TextIO | None = None,
) -> int:
    """Synchronous CLI entrypoint returning process exit code (0 on success)."""
    err = stream if stream is not None else sys.stderr
    try:
        coro = run_cli_async(
            argv, runtime=runtime, llm_provider=llm_provider, stream=stream
        )
        code, _ = asyncio.run(coro)
        return code
    except PermissionError as exc:
        err.write(f"error: {exc}\n")
        return 2
    except Exception as exc:
        err.write(f"error: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
