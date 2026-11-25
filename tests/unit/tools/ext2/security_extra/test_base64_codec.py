"""Unit tests for ext2 tool `base64_codec`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.base64_codec import (
    Base64CodecArgs,
    Base64CodecTool,
)


async def test_base64_codec_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = Base64CodecTool()
    spec = tool.spec()
    assert spec.name == "base64_codec"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = Base64CodecArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
