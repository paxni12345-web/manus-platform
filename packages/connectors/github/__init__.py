"""GitHub connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports GitHubConnector; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.github.tools import GitHubConnector

__all__ = ["GitHubConnector"]
