"""Unit tests for ext2 tool `prompt_injection_scan`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.prompt_injection_scan import (
    PromptInjectionScanArgs,
    PromptInjectionScanTool,
)


async def test_prompt_injection_scan_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PromptInjectionScanTool()
    spec = tool.spec()
    assert spec.name == "prompt_injection_scan"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PromptInjectionScanArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
