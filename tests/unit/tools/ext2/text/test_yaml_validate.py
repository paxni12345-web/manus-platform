"""Unit tests for ext2 tool `yaml_validate`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.yaml_validate import YamlValidateArgs, YamlValidateTool


async def test_yaml_validate_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = YamlValidateTool()
    spec = tool.spec()
    assert spec.name == "yaml_validate"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = YamlValidateArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
