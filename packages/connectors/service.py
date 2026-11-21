"""High-level ConnectorService managing linked accounts and task tool assembly.

Callers: API connectors router and worker runtime tool builder.
Constraints: Raises AuthRequiredError when no active account exists; checks scopes.
"""

from __future__ import annotations

from collections.abc import Iterable

from packages.connectors.audit import ConnectorAuditLogger
from packages.connectors.cache import ConnectorReadCache
from packages.connectors.errors import AuthRequiredError
from packages.connectors.registry import ConnectorRegistry
from packages.connectors.tool_factory import BoundConnectorTool, build_connector_tools
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.connector import ConnectorAccount, ConnectorStatus


class ConnectorService:
    """Coordinates ConnectorRegistry, linked accounts, and per-task tool building."""

    def __init__(
        self,
        registry: ConnectorRegistry,
        *,
        cache: ConnectorReadCache | None = None,
        audit_logger: ConnectorAuditLogger | None = None,
    ) -> None:
        self._registry = registry
        self._cache = cache or ConnectorReadCache()
        self._audit = audit_logger or ConnectorAuditLogger()
        self._accounts: dict[str, ConnectorAccount] = {}

    def link_account(
        self,
        *,
        owner_id: str,
        connector_id: str,
        scopes_granted: Iterable[str],
        owner_type: str = "user",
        account_id: str | None = None,
    ) -> ConnectorAccount:
        """Link or update an active connector account for an owner."""
        self._registry.get(connector_id)
        acct = ConnectorAccount(
            id=account_id or new_ulid(),
            owner_type="org" if owner_type == "org" else "user",
            owner_id=owner_id,
            connector_id=connector_id,
            status=ConnectorStatus.active,
            scopes_granted=frozenset(scopes_granted),
            created_at=utc_now(),
        )
        self._accounts[acct.id] = acct
        return acct

    def unlink_account(self, account_id: str, *, owner_id: str) -> bool:
        """Revoke and remove a linked account owned by owner_id."""
        acct = self._accounts.get(account_id)
        if acct is None or acct.owner_id != owner_id:
            return False
        self._accounts.pop(account_id, None)
        self._cache.invalidate_account(account_id)
        return True

    def list_accounts(self, owner_id: str) -> list[ConnectorAccount]:
        """List all linked accounts belonging to owner_id."""
        return [a for a in self._accounts.values() if a.owner_id == owner_id]

    def build_task_tools(
        self, *, owner_id: str, connector_ids: Iterable[str]
    ) -> list[BoundConnectorTool]:
        """Assemble bound tools for each requested connector, failing if unlinked."""
        tools: list[BoundConnectorTool] = []
        for cid in connector_ids:
            connector = self._registry.get(cid)
            acct = next(
                (
                    a
                    for a in self._accounts.values()
                    if a.owner_id == owner_id
                    and a.connector_id == cid
                    and a.status == ConnectorStatus.active
                ),
                None,
            )
            if acct is None:
                raise AuthRequiredError(cid)
            tools.extend(
                build_connector_tools(
                    connector=connector,
                    account=acct,
                    calling_owner_id=owner_id,
                    cache=self._cache,
                    audit_logger=self._audit,
                )
            )
        return tools


__all__ = ["ConnectorService"]
