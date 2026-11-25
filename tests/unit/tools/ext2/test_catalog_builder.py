"""Unit tests for packages.tools.ext2.catalog_builder."""

from __future__ import annotations

import json
from typing import Any

from packages.contracts.tool import RiskLevel, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.catalog_builder import (
    build_catalog,
    export_catalog_json,
    export_catalog_markdown,
)
from packages.tools.ext2.cost_tags import CostTag, CostTagRegistry, CostTier


class _DemoTool(Ext2Tool):
    tool_name = "demo_cat_tool"
    tool_description = "Demo catalog tool"
    tool_category = "devtools"
    tool_risk = RiskLevel.medium

    async def execute(self, args: Any, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output="ok")


def test_build_and_export_catalog_matches_tool_spec() -> None:
    costs = CostTagRegistry()
    costs.register("demo_cat_tool", CostTag(tier=CostTier.compute))
    entries = build_catalog([_DemoTool()], cost_registry=costs)

    assert len(entries) == 1
    assert entries[0].name == "demo_cat_tool"
    assert entries[0].category == "devtools"
    assert entries[0].risk == RiskLevel.medium
    assert entries[0].cost_tier == CostTier.compute

    parsed = json.loads(export_catalog_json(entries))
    assert parsed[0]["name"] == "demo_cat_tool"
    md = export_catalog_markdown(entries)
    assert "`demo_cat_tool`" in md
