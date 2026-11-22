"""Unit tests for spec_engine.catalog_builder."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.connectors.spec_engine.catalog_builder import build_catalog
from packages.connectors.spec_engine.schema import parse_spec_yaml


def test_catalog_builder_matches_specs_and_filters_sunset() -> None:
    s1 = parse_spec_yaml(
        """
spec_version: "1.0"
id: notion_ext
name: Notion Ext
category: productivity
base_url: https://api.notion.com
tools:
  - name: search
    description: Search pages
    method: GET
    path: /v1/search
"""
    )
    s2 = parse_spec_yaml(
        """
spec_version: "1.0"
id: legacy_api
name: Legacy API
base_url: https://legacy.example.com
deprecation:
  deprecated: true
  sunset_at: "2020-01-01T00:00:00Z"
tools:
  - name: ping
    description: Ping
    method: GET
    path: /ping
"""
    )
    catalog = build_catalog([s1, s2], now=datetime(2026, 1, 1, tzinfo=UTC))
    assert len(catalog) == 1
    assert catalog[0].id == "notion_ext"
    assert catalog[0].category == "productivity"
    assert catalog[0].tools[0].name == "search"
