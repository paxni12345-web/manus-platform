"""Unit tests for ext2 tool `hmac_verify`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.hmac_verify import (
    HmacVerifyArgs,
    HmacVerifyTool,
)


async def test_hmac_verify_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = HmacVerifyTool()
    spec = tool.spec()
    assert spec.name == "hmac_verify"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = HmacVerifyArgs
    res = await tool.run(args_cls(data="msg", secret="k", signature="00"), ctx)
    assert res.ok is True
