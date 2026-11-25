"""Unit tests for ext2 tool `openapi_validate`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.openapi_validate import (
    OpenapiValidateArgs,
    OpenapiValidateTool,
)


async def test_openapi_validate_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = OpenapiValidateTool()
    spec = tool.spec()
    assert spec.name == "openapi_validate"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = OpenapiValidateArgs
    res = await tool.run(args_cls(source="openapi: 3.1.0\npaths: {}"), ctx)
    assert res.ok is True
