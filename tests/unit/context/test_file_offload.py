"""Unit tests for packages/context/file_offload.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.context.file_offload import FileOffloader
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.llm import ToolResultBlock


def test_small_tool_result_stays_inline(tmp_workspace: Path) -> None:
    """Payloads at or below threshold bytes remain inline without disk writes."""
    offloader = FileOffloader(tmp_workspace, threshold_bytes=256)
    block = ToolResultBlock(tool_use_id="call_1", content="small-ok")

    updated, outcome = offloader.offload_tool_result(block)
    assert outcome.offloaded is False
    assert outcome.relative_path is None
    assert outcome.original_bytes == len(b"small-ok")
    assert updated == block
    assert not (tmp_workspace / ".agent/offload").exists()


def test_large_tool_result_offloaded_with_preview_and_roundtrip(
    tmp_workspace: Path,
) -> None:
    """Oversized output moves to `.agent/offload/`, returning path + head/tail."""
    offloader = FileOffloader(tmp_workspace, threshold_bytes=128, preview_chars=300)
    large_payload = "\n".join([f"LINE-{idx:04d}-PAYLOAD" for idx in range(60)])
    block = ToolResultBlock(tool_use_id="call_2", content=large_payload)

    updated, outcome = offloader.offload_tool_result(block, name_hint="pytest run")
    assert outcome.offloaded is True
    assert outcome.relative_path is not None
    assert outcome.relative_path.startswith(".agent/offload/pytest-run-")
    assert isinstance(updated.content, str)
    assert outcome.relative_path in updated.content
    assert "LINE-0000-PAYLOAD" in updated.content
    assert "LINE-0059-PAYLOAD" in updated.content
    assert len(updated.content.encode("utf-8")) < outcome.original_bytes
    assert offloader.read_offloaded(outcome.relative_path) == large_payload


def test_structured_list_content_and_traversal_blocked(
    tmp_workspace: Path,
) -> None:
    """Structured tool result lists offload cleanly; traversal raises PATH_TRAVERSAL."""
    offloader = FileOffloader(tmp_workspace, threshold_bytes=40)
    block = ToolResultBlock(
        tool_use_id="call_3",
        content=[{"row": idx, "val": "x" * 20} for idx in range(5)],
    )
    updated, outcome = offloader.offload_tool_result(block)
    assert outcome.offloaded is True
    assert isinstance(updated.content, str)
    assert outcome.relative_path is not None

    with pytest.raises(AppError) as exc_info:
        offloader.read_offloaded("../../etc/passwd")
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL
