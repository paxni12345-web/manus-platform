"""Unit tests for ext2 tool `password_strength`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.password_strength import (
    PasswordStrengthArgs,
    PasswordStrengthTool,
)


async def test_password_strength_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PasswordStrengthTool()
    spec = tool.spec()
    assert spec.name == "password_strength"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PasswordStrengthArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
