"""Unit tests for ext2 tool `text_template_fill`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.text_template_fill import (
    TextTemplateFillArgs,
    TextTemplateFillTool,
)


async def test_text_template_fill_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = TextTemplateFillTool()
    spec = tool.spec()
    assert spec.name == "text_template_fill"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = TextTemplateFillArgs
    res = await tool.run(args_cls(text="Hi {{name}}", variables={"name": "Iris"}), ctx)
    assert res.ok is True
