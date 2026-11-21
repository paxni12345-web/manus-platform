"""LINE connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports LineConnector; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.line.tools import LineConnector

__all__ = ["LineConnector"]
