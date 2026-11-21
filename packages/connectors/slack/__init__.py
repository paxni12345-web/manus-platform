"""Slack connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports SlackConnector; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.slack.tools import SlackConnector

__all__ = ["SlackConnector"]
