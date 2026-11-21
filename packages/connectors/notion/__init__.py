"""Notion connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports NotionConnector; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.notion.tools import NotionConnector

__all__ = ["NotionConnector"]
