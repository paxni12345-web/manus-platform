"""Unit tests for ParallelToolExecutor serialization, concurrency cap, and ordering."""

from __future__ import annotations

import asyncio

import pytest

from packages.agent_core.cancel_token import CancelToken, TaskCancelledError
from packages.agent_core.parallel_executor import (
    ParallelToolExecutor,
    extract_target_paths,
    has_path_conflict,
    is_parallel_safe,
)
from packages.contracts.common import new_task_id
from packages.contracts.llm import ToolUseBlock
from packages.contracts.tool import RiskLevel, ToolSpec


def _call(cid: str, name: str, **inp: object) -> ToolUseBlock:
    return ToolUseBlock(id=cid, name=name, input=dict(inp))


def _spec(name: str, *, read_only: bool = False) -> ToolSpec:
    return ToolSpec(
        name=name,
        description=f"{name} spec",
        json_schema={"type": "object", "properties": {}},
        risk=RiskLevel.low,
        read_only=read_only,
    )


async def test_write_tools_do_not_parallelize_on_same_file() -> None:
    """Writes/edits on same file and mixed write+read run strictly sequentially."""
    specs = {
        "file_write": _spec("file_write", read_only=False),
        "file_edit": _spec("file_edit", read_only=False),
        "file_read": _spec("file_read", read_only=True),
    }
    calls = [
        _call("c1", "file_write", path="out/report.md", content="v1"),
        _call("c2", "file_edit", path="./out/report.md", old="v1", new="v2"),
        _call("c3", "file_read", path="out/report.md"),
        _call("c4", "file_write", path="out/report.md", content="v3"),
    ]
    assert has_path_conflict([calls[0], calls[1]]) is True
    assert extract_target_paths(calls[1]) == frozenset({"out/report.md"})

    events: list[str] = []
    active = 0
    max_active = 0

    async def _run(call: ToolUseBlock) -> str:
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        events.append(f"start:{call.id}")
        await asyncio.sleep(0.01)
        events.append(f"end:{call.id}")
        active -= 1
        return f"res:{call.id}"

    ex = ParallelToolExecutor(resolver=specs, max_concurrency=4)
    res = await ex.execute_batch(calls, _run)

    assert max_active == 1
    assert res.parallel_batches == 0
    assert res.serialized_calls == 4
    assert res.items == ("res:c1", "res:c2", "res:c3", "res:c4")
    assert events == [
        "start:c1",
        "end:c1",
        "start:c2",
        "end:c2",
        "start:c3",
        "end:c3",
        "start:c4",
        "end:c4",
    ]


async def test_shell_and_browser_mutating_calls_strictly_serialize() -> None:
    """shell_* and browser_* always serialize even when adjacent to file_read."""
    specs = {
        "file_read": _spec("file_read", read_only=True),
        "shell_exec": _spec("shell_exec", read_only=True),
        "browser_click": _spec("browser_click", read_only=True),
    }
    assert is_parallel_safe(_call("s", "shell_exec"), specs["shell_exec"]) is False
    assert (
        is_parallel_safe(_call("b", "browser_click"), specs["browser_click"]) is False
    )

    calls = [
        _call("r1", "file_read", path="a.txt"),
        _call("sh", "shell_exec", command="ls"),
        _call("br", "browser_click", selector="#go"),
        _call("r2", "file_read", path="b.txt"),
    ]
    active = 0
    overlap_on_mutating = False

    async def _run(call: ToolUseBlock) -> str:
        nonlocal active, overlap_on_mutating
        active += 1
        if call.name in {"shell_exec", "browser_click"} and active > 1:
            overlap_on_mutating = True
        await asyncio.sleep(0.01)
        active -= 1
        return call.id

    res = await ParallelToolExecutor(resolver=specs).execute_batch(calls, _run)
    assert overlap_on_mutating is False
    assert res.items == ("r1", "sh", "br", "r2")
    assert res.serialized_calls == 4


async def test_read_only_calls_parallelize_bounded_and_preserve_order() -> None:
    """Consecutive read-only calls run up to max_concurrency=4 and keep call order."""
    specs = {"file_read": _spec("file_read", read_only=True)}
    calls = [_call(f"r{i}", "file_read", path=f"f{i}.txt") for i in range(6)]
    delays = {"r0": 0.05, "r1": 0.01, "r2": 0.03, "r3": 0.02, "r4": 0.02, "r5": 0.01}

    active = 0
    max_active = 0

    async def _run(call: ToolUseBlock) -> str:
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(delays[call.id])
        active -= 1
        return call.id

    ex = ParallelToolExecutor(resolver=specs, max_concurrency=4)
    res = await ex.execute_batch(calls, _run)

    assert 1 < max_active <= 4
    assert res.max_observed_concurrency == max_active
    assert res.parallel_batches == 1
    assert res.parallelized_calls == 6
    assert res.items == ("r0", "r1", "r2", "r3", "r4", "r5")


async def test_unknown_tool_serializes_and_cancel_token_stops_batch() -> None:
    """Unknown metadata defaults to serial; CancelToken aborts execution cleanly."""
    assert is_parallel_safe(_call("u1", "custom_tool"), None) is False
    token = CancelToken(new_task_id())
    await token.cancel("stop")
    ex = ParallelToolExecutor(
        resolver={"file_read": _spec("file_read", read_only=True)}
    )

    async def _never(call: ToolUseBlock) -> str:
        return call.id

    with pytest.raises(TaskCancelledError):
        await ex.execute_batch(
            [_call("r1", "file_read", path="x.txt")], _never, cancel_token=token
        )
