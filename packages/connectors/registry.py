"""Registry of enabled SaaS connectors with duplicate and policy guards.

Callers: ConnectorService and application bootstrap.
Constraints: Rejects duplicate connector IDs; filters by enabled flags/allowlist.
"""

from __future__ import annotations

from collections.abc import Iterable

from packages.connectors.base import Connector


class DuplicateConnectorError(ValueError):
    """Raised when registering a connector_id that is already present."""


class ConnectorRegistry:
    """Ordered registry of available SaaS Connector implementations."""

    def __init__(self, connectors: Iterable[Connector] = ()) -> None:
        self._connectors: dict[str, Connector] = {}
        for connector in connectors:
            self.register(connector)

    def register(self, connector: Connector) -> Connector:
        """Register a connector by spec.id, raising DuplicateConnectorError if taken."""
        cid = connector.spec.id
        if cid in self._connectors:
            raise DuplicateConnectorError(f"Connector {cid!r} is already registered")
        self._connectors[cid] = connector
        return connector

    def get(self, connector_id: str) -> Connector:
        """Return registered Connector or raise KeyError."""
        connector = self._connectors.get(connector_id)
        if connector is None:
            raise KeyError(f"Unknown connector: {connector_id!r}")
        return connector

    def find(self, connector_id: str) -> Connector | None:
        """Return registered Connector or None if absent."""
        return self._connectors.get(connector_id)

    def list_enabled(
        self,
        *,
        allowed_ids: Iterable[str] | None = None,
        denied_ids: Iterable[str] = (),
    ) -> list[Connector]:
        """List registered connectors filtered by optional allow/deny sets."""
        denied = set(denied_ids)
        allowed = set(allowed_ids) if allowed_ids is not None else None
        result: list[Connector] = []
        for cid, conn in self._connectors.items():
            if cid in denied:
                continue
            if allowed is not None and cid not in allowed:
                continue
            result.append(conn)
        return result


__all__ = ["ConnectorRegistry", "DuplicateConnectorError"]
