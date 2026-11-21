"""Google Drive connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports GoogleDriveConnector; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.google_drive.tools import GoogleDriveConnector

__all__ = ["GoogleDriveConnector"]
