"""Unit tests for `packages.tools.output_truncation`.

Callers: Pytest B09 unit test suite.
Constraints: Tests head+tail split, >20KB offload to workspace, and hint paths.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.tools.base import ToolContext
from packages.tools.output_truncation import (
    DEFAULT_MAX_OUTPUT_BYTES,
    truncate_text,
    truncate_tool_output,
)
from packages.tools.result_store import InMemoryArtifactStore


def test_truncate_text_keeps_head_and_tail_under_budget() -> None:
    small = "short output"
    small_res = truncate_text(small, max_bytes=512)
    assert small_res.was_truncated is False
    assert small_res.content == small

    head_marker = "HEAD_ANCHOR_" + ("H" * 600)
    tail_marker = ("T" * 600) + "_TAIL_ANCHOR"
    large = f"{head_marker}\n" + ("middle line\n" * 40) + f"\n{tail_marker}"

    res = truncate_text(
        large, max_bytes=400, offload_path=".agent/tool_outputs/s1-shell.txt"
    )
    assert res.was_truncated is True
    assert isinstance(res.content, str)
    assert res.kept_bytes <= 400
    assert res.content.startswith("HEAD_ANCHOR_")
    assert res.content.endswith("_TAIL_ANCHOR")
    assert ".agent/tool_outputs/s1-shell.txt" in res.content


@pytest.mark.asyncio
async def test_truncate_tool_output_offloads_over_20kb_to_workspace_and_store(
    tmp_path: Path,
) -> None:
    store = InMemoryArtifactStore()
    ctx = ToolContext(
        task_id="task-7",
        step_id="step-7",
        workspace_dir=tmp_path,
        result_store=store,
    )
    payload = "START\n" + ("line data payload\n" * 1500) + "END"
    assert len(payload.encode("utf-8")) > DEFAULT_MAX_OUTPUT_BYTES

    outcome = await truncate_tool_output(payload, ctx=ctx, tool_name="shell_exec")
    assert outcome.was_truncated is True
    assert outcome.offload_path == ".agent/tool_outputs/step-7-shell_exec.txt"
    assert outcome.storage_key is not None
    assert outcome.kept_bytes <= DEFAULT_MAX_OUTPUT_BYTES
    assert isinstance(outcome.content, str)
    assert outcome.offload_path in outcome.content

    offloaded_file = tmp_path / outcome.offload_path
    assert offloaded_file.read_text(encoding="utf-8") == payload
    stored_bytes = await store.get_bytes(outcome.storage_key)
    assert stored_bytes.decode("utf-8") == payload
