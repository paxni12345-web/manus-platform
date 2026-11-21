"""Google Calendar connector package.

Callers: ConnectorRegistry, ConnectorService, and unit tests.
Constraints: Exports GoogleCalendarConnector; no agent_core or packages.tools imports.
"""

from __future__ import annotations

from packages.connectors.google_calendar.tools import GoogleCalendarConnector

__all__ = ["GoogleCalendarConnector"]
