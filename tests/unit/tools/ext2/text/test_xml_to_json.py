"""Unit tests for ext2 tool `xml_to_json`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.xml_to_json import XmlToJsonArgs, XmlToJsonTool


async def test_xml_to_json_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = XmlToJsonTool()
    spec = tool.spec()
    assert spec.name == "xml_to_json"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = XmlToJsonArgs
    res = await tool.run(args_cls(text="<item>hello</item>"), ctx)
    assert res.ok is True
    bad = await tool.run(args_cls(text="<!DOCTYPE foo><x/>"), ctx)
    assert bad.ok is False
