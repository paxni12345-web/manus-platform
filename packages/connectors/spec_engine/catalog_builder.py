"""Connector catalog builder for UI and documentation.

Callers: API connectors router, docs generator.
Constraints: Excludes sunset connectors; reflects auth, category, tools, deprecation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from packages.connectors.spec_engine.deprecation import (
    filter_active_specs,
    is_deprecated,
)
from packages.connectors.spec_engine.risk_policy import classify_tool_risk
from packages.connectors.spec_engine.schema import ConnectorSpecFile


@dataclass(frozen=True, slots=True)
class CatalogToolSummary:
    """Public summary of a tool exposed by a connector."""

    name: str
    description: str
    risk: str
    is_read_only: bool


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """Catalog metadata entry for a single active connector."""

    id: str
    name: str
    description: str
    category: str
    mode: str
    auth_type: str
    deprecated: bool
    sunset_at: str | None = None
    replacement_id: str | None = None
    tools: list[CatalogToolSummary] = field(default_factory=list)


def build_catalog(
    specs: list[ConnectorSpecFile],
    *,
    now: datetime | None = None,
) -> list[CatalogEntry]:
    """Build sorted catalog entries for all non-sunset connectors."""
    active = filter_active_specs(specs, now=now)
    entries: list[CatalogEntry] = []
    for spec in sorted(active, key=lambda s: s.id):
        tool_summaries: list[CatalogToolSummary] = []
        for tool in spec.tools:
            method = "GET" if tool.mode == "db" else tool.method
            risk = classify_tool_risk(
                method,
                name=tool.name,
                path=tool.path,
                explicit_risk=tool.risk,
                requires_approval=tool.requires_approval,
            )
            tool_summaries.append(
                CatalogToolSummary(
                    name=tool.name,
                    description=tool.description,
                    risk=risk.value,
                    is_read_only=(method == "GET" and risk.value == "low"),
                )
            )
        entries.append(
            CatalogEntry(
                id=spec.id,
                name=spec.name,
                description=spec.description,
                category=spec.category,
                mode=spec.mode,
                auth_type=spec.auth.type,
                deprecated=is_deprecated(spec),
                sunset_at=spec.deprecation.sunset_at if spec.deprecation else None,
                replacement_id=(
                    spec.deprecation.replacement_id if spec.deprecation else None
                ),
                tools=tool_summaries,
            )
        )
    return entries


__all__ = ["CatalogEntry", "CatalogToolSummary", "build_catalog"]
