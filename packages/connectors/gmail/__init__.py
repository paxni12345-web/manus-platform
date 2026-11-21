"""Gmail connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports GmailConnector only; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.gmail.tools import GmailConnector

__all__ = ["GmailConnector"]
