"""Unit tests for packages/agent_core/runtime.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.agent_core.runtime import AgentRuntime, run_task
from packages.config.settings import DatabaseSettings, Settings
from packages.contracts.events.base import EventType
from packages.contracts.llm import (
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.contracts.task import TaskMode, TaskStatus
from packages.llm.providers.mock import MockProvider
from packages.sandbox import FakeProvider


def _settings() -> Settings:
    return Settings(
        app_env="test",
        db=DatabaseSettings(
            url="postgresql+asyncpg://manus:manus@localhost:5432/manus"
        ),
    )


def _tool_call(cid: str, name: str, inp: dict[str, Any]) -> LLMResponse:
    return LLMResponse(
        content=[TextBlock(text=name), ToolUseBlock(id=cid, name=name, input=inp)],
        stop_reason=StopReason.tool_use,
        usage=Usage(tokens_in=20, tokens_out=20),
        model="claude-sonnet-4-6",
    )


async def test_runtime_from_settings_swap_and_tool_context(tmp_path: Path) -> None:
    rt = AgentRuntime.from_settings(_settings(), workspace_root=tmp_path)
    p2 = MockProvider(["Swapped ok."])
    sbx2 = FakeProvider(_settings())
    assert rt.swap_llm_provider(p2) is rt
    assert rt.swap_sandbox_provider(sbx2) is rt
    assert rt.llm_provider is p2 and rt.sandbox_provider is sbx2

    ctx = await rt.build_tool_context("tsk_test123", user_id="usr_test123")
    assert ctx.workspace_dir == tmp_path
    assert ctx.sandbox is not None
    await ctx.sandbox.write_file("hello.txt", "world")
    assert (tmp_path / "hello.txt").read_text(encoding="utf-8") == "world"


async def test_runtime_run_task_and_resume_with_user_reply(tmp_path: Path) -> None:
    prov = MockProvider(
        [
            _tool_call("c1", "file_write", {"path": "note.txt", "content": "hi\n"}),
            _tool_call(
                "c2",
                "finish",
                {
                    "summary": "Wrote note.txt",
                    "deliverables": [{"path": "note.txt", "description": "Note file"}],
                },
            ),
        ]
    )
    rt0 = AgentRuntime.from_settings(
        _settings(), workspace_root=tmp_path, llm_provider=prov
    )
    res = await run_task(
        "Create note.txt",
        runtime=rt0,
        mode=TaskMode.fast,
        skip_planning=True,
    )
    assert res.status == TaskStatus.done
    assert (tmp_path / "note.txt").read_text(encoding="utf-8") == "hi\n"

    rt = AgentRuntime.from_settings(
        _settings(),
        workspace_root=tmp_path,
        llm_provider=MockProvider(
            [
                _tool_call("a1", "ask_user", {"question": "What format?"}),
                _tool_call("a2", "finish", {"summary": "Resumed and finished"}),
            ]
        ),
    )
    paused = await rt.run_task("Generate report", skip_planning=True)
    assert paused.status == TaskStatus.waiting_user
    assert paused.paused_reason == "ask_user"

    resumed = await rt.resume_task(paused.state.task_id, user_reply="Markdown please")
    assert resumed.status == TaskStatus.done
    assert "Resumed and finished" in resumed.summary
    assert any("Markdown please" in str(m.content) for m in resumed.state.messages)
    evs = rt.list_events(paused.state.task_id)
    assert any(e.type == EventType.task_started for e in evs)
    assert any(e.type == EventType.task_done for e in evs)
