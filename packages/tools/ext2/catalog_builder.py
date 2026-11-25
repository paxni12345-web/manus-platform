"""Catalog builder generating JSON and Markdown docs from registered ext2 tools.

Callers: docs/UI generators and unit tests.
Constraints: Imports only packages.contracts and packages.tools; <= 300 LOC.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence

from pydantic import BaseModel

from packages.contracts.common import JsonDict
from packages.contracts.tool import RiskLevel
from packages.tools.base import Tool
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.cost_tags import CostTagRegistry, CostTier


class ToolCatalogEntry(BaseModel):
    """Serializable documentation entry for a single tool."""

    name: str
    description: str
    category: str
    risk: RiskLevel
    read_only: bool
    timeout_s: int
    parameters_schema: JsonDict
    cost_tier: CostTier = CostTier.free


def build_catalog(
    tools: Iterable[Tool],
    *,
    cost_registry: CostTagRegistry | None = None,
) -> list[ToolCatalogEntry]:
    """Build sorted ToolCatalogEntry records directly from Tool instances."""
    entries: list[ToolCatalogEntry] = []
    for tool in tools:
        spec = tool.spec()
        category = tool.tool_category if isinstance(tool, Ext2Tool) else "general"
        cost_tier = (
            cost_registry.get(spec.name).tier
            if cost_registry is not None
            else CostTier.free
        )
        entries.append(
            ToolCatalogEntry(
                name=spec.name,
                description=spec.description,
                category=category,
                risk=spec.risk,
                read_only=spec.read_only,
                timeout_s=spec.timeout_s,
                parameters_schema=spec.json_schema,
                cost_tier=cost_tier,
            )
        )
    return sorted(entries, key=lambda item: (item.category, item.name))


def export_catalog_json(entries: Sequence[ToolCatalogEntry]) -> str:
    """Serialize catalog entries to formatted JSON."""
    return json.dumps([entry.model_dump(mode="json") for entry in entries], indent=2)


def export_catalog_markdown(entries: Sequence[ToolCatalogEntry]) -> str:
    """Render catalog entries as a Markdown table."""
    lines = [
        "| Name | Category | Risk | Read-Only | Cost Tier | Description |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for e in entries:
        desc = e.description.replace("\n", " ").replace("|", "\\|")
        lines.append(
            f"| `{e.name}` | {e.category} | {e.risk.value} | "
            f"{e.read_only} | {e.cost_tier.value} | {desc} |"
        )
    return "\n".join(lines)


__all__ = [
    "ToolCatalogEntry",
    "build_catalog",
    "export_catalog_json",
    "export_catalog_markdown",
]
