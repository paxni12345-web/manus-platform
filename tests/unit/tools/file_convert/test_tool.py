"""Unit tests for packages/tools/file_convert/tool.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from packages.contracts.common import new_task_id
from packages.contracts.errors import ErrorCode
from packages.tools.base import ToolContext
from packages.tools.file_convert import FileConvertArgs, FileConvertTool


class _TimeoutProc:
    def __init__(self) -> None:
        self.returncode = 1
        self.killed = False

    def communicate(self, timeout: int | None = None) -> tuple[bytes, bytes]:
        if not self.killed:
            raise subprocess.TimeoutExpired(cmd="libreoffice", timeout=timeout or 1)
        return b"", b""

    def kill(self) -> None:
        self.killed = True


@pytest.mark.asyncio
async def test_file_convert_rejects_unsupported_and_handles_timeout(
    tmp_path: Path,
) -> None:
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    (tmp_path / "data.bin").write_bytes(b"123")
    tool = FileConvertTool()

    res_bad = await tool.run(FileConvertArgs(path="data.bin", to="pdf"), ctx)
    assert res_bad.ok is False
    assert res_bad.error is not None
    assert res_bad.error.code == ErrorCode.VALIDATION_ERROR

    (tmp_path / "doc.docx").write_bytes(b"PK-DOCX")

    def slow_popen(_cmd: list[str], **_kwargs: Any) -> _TimeoutProc:
        return _TimeoutProc()

    tool_to = FileConvertTool(timeout_s=1, popen_factory=slow_popen)  # type: ignore[arg-type]
    res_to = await tool_to.run(FileConvertArgs(path="doc.docx", to="pdf"), ctx)
    assert res_to.ok is False
    assert res_to.error is not None
    assert res_to.error.code == ErrorCode.TOOL_TIMEOUT
