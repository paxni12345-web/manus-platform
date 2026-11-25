"""Unit tests for ext2 tool `jwt_decode`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.jwt_decode import JwtDecodeArgs, JwtDecodeTool


async def test_jwt_decode_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = JwtDecodeTool()
    spec = tool.spec()
    assert spec.name == "jwt_decode"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = JwtDecodeArgs
    res = await tool.run(args_cls(data="eyJhbGciOiJub25lIn0.eyJzdWIiOiJ1MSJ9.sig"), ctx)
    assert res.ok is True
