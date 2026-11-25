"""Unit tests for packages.tools.ext2.loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.contracts.org import OrgPolicy
from packages.contracts.tool import ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.loader import discover_ext2_tools, load_ext2_tools
from packages.tools.registry import ToolRegistry


class _AnalyticsTool(Ext2Tool):
    tool_name = "an_tool"
    tool_description = "Analytics"
    tool_category = "analytics"

    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output="ok")


class _DevTool(Ext2Tool):
    tool_name = "dev_tool"
    tool_description = "Dev"
    tool_category = "devtools"

    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output="ok")


def test_disabled_category_hides_tool() -> None:
    registry = ToolRegistry()
    res = load_ext2_tools(
        [_AnalyticsTool(), _DevTool()],
        registry,
        disabled_categories={"analytics"},
    )
    assert res.loaded == ["dev_tool"]
    assert "an_tool" in res.skipped
    assert registry.names() == ["dev_tool"]


def test_feature_flag_and_org_policy_filtering() -> None:
    registry = ToolRegistry()
    policy = OrgPolicy(allowed_tools=["an_tool"], denied_tools=[])
    res = load_ext2_tools(
        [_AnalyticsTool(), _DevTool()],
        registry,
        feature_flags={"ext2.analytics": True},
        org_policy=policy,
    )
    assert res.loaded == ["an_tool"]
    assert res.skipped["dev_tool"] == "denied by org policy"


def test_discover_ext2_tools_from_tmp_path(tmp_path: Path) -> None:
    cat_dir = tmp_path / "sample_cat"
    cat_dir.mkdir()
    (cat_dir / "my_tool.py").write_text(
        "from __future__ import annotations\n"
        "from typing import Any\n"
        "from packages.contracts.tool import ToolResult\n"
        "from packages.tools.base import ToolContext\n"
        "from packages.tools.ext2.base import Ext2Tool\n"
        "class SampleDiscoveredTool(Ext2Tool):\n"
        "    tool_name = 'sample_discovered'\n"
        "    tool_description = 'Discovered tool'\n"
        "    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:\n"
        "        return ToolResult(ok=True, output='ok')\n",
        encoding="utf-8",
    )
    tools = discover_ext2_tools(tmp_path)
    assert [t.name for t in tools] == ["sample_discovered"]
