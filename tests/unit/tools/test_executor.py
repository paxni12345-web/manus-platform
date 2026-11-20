"""Unit tests for `packages.tools.executor`.

Callers: Pytest B09 unit test suite.
Constraints: Tests timeout->ToolError, exception containment, events, audit, truncate.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from packages.contracts.common import JsonDict
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.executor import ToolExecutor
from packages.tools.registry import ToolRegistry
from packages.tools.result_store import InMemoryArtifactStore, ToolResultStore
from packages.tools.schema_utils import build_tool_spec


class _EmptyArgs(BaseModel):
    pass


class _SlowTool(Tool):
    args_model = _EmptyArgs

    def spec(self) -> ToolSpec:
        return build_tool_spec("slow_tool", "Sleeps", _EmptyArgs, timeout_s=1)

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        await asyncio.sleep(5)
        return ToolResult(ok=True, output="never")


class _ExplodingTool(Tool):
    args_model = _EmptyArgs

    def spec(self) -> ToolSpec:
        return build_tool_spec(
            "boom_tool",
            "Raises",
            _EmptyArgs,
            risk=RiskLevel.medium,
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        raise RuntimeError("boom with sk-ant-api03-secretvalue1234567890abcd")


class _LoudTool(Tool):
    args_model = _EmptyArgs

    def spec(self) -> ToolSpec:
        return build_tool_spec("loud_tool", "Large output", _EmptyArgs)

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output="Z" * 1200)


class _SpyEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[str, EventType, JsonDict]] = []

    async def emit(
        self, task_id: Any, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((str(task_id), event_type, payload))


class _SpyAudit:
    def __init__(self) -> None:
        self.records: list[tuple[str, str, str, JsonDict]] = []

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: JsonDict,
        ip: str | None = None,
    ) -> None:
        _ = ip
        self.records.append((actor, action, target, meta))


@pytest.mark.asyncio
async def test_executor_timeout_returns_retryable_tool_error(tmp_path: Path) -> None:
    reg = ToolRegistry([_SlowTool()])
    emitter = _SpyEmitter()
    executor = ToolExecutor(reg, event_emitter=emitter)
    ctx = ToolContext(task_id="t1", step_id="s1", workspace_dir=tmp_path)

    res = await executor.execute("slow_tool", {}, ctx, timeout_s=0.05)
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.TOOL_TIMEOUT
    assert res.error.retryable is True
    assert [e[1] for e in emitter.events] == [
        EventType.tool_call,
        EventType.tool_result,
    ]


@pytest.mark.asyncio
async def test_executor_contains_exceptions_audits_and_persists_truncation(
    tmp_path: Path,
) -> None:
    reg = ToolRegistry([_ExplodingTool(), _LoudTool()])
    audit = _SpyAudit()
    store = ToolResultStore(object_store=InMemoryArtifactStore())
    executor = ToolExecutor(
        reg, audit_sink=audit, result_store=store, max_output_bytes=300
    )
    ctx = ToolContext(task_id="t2", step_id="s2", user_id="u-1", workspace_dir=tmp_path)

    err_res = await executor.execute("boom_tool", {}, ctx)
    assert err_res.ok is False
    assert err_res.error is not None
    assert err_res.error.code == ErrorCode.INTERNAL_ERROR
    assert "sk-ant-api03" not in err_res.error.message
    assert len(audit.records) == 1
    assert audit.records[0][1] == "tool.boom_tool"

    loud_res = await executor.execute("loud_tool", {}, ctx.with_step("s3"))
    assert loud_res.ok is True
    assert isinstance(loud_res.output, str)
    assert "OUTPUT TRUNCATED" in loud_res.output
    saved = await store.load_for_step("t2", "s3", "loud_tool")
    assert saved.truncated is True
    assert saved.output == "Z" * 1200

    missing_res = await executor.execute("unknown_tool", {}, ctx.with_step("s4"))
    assert missing_res.ok is False
    assert missing_res.error is not None
    assert missing_res.error.code == ErrorCode.VALIDATION_ERROR
