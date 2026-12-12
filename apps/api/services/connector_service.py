"""API-to-Connectors bridge enforcing OrgPolicy allow/deny rules.

Callers: apps/api/routers/connectors.py and unit tests.
Constraints: ADR-013 compliant (never imports agent_core/tools/llm/context/sandbox).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.db.repositories.connector_repo import ConnectorRepository
from packages.orgs.policy import PolicyEvaluator


@dataclass
class ConnectorService:
    """Bridges connector account/OAuth operations with OrgPolicy enforcement."""

    _accounts: dict[str, dict[str, Any]] = field(default_factory=dict)

    def assert_connector_allowed(
        self, connector_id: str, org_policy: dict[str, Any] | None = None
    ) -> None:
        """Raise TOOL_POLICY_DENIED if `org_policy` forbids `connector_id`."""
        pol = org_policy or {}
        denied = set(pol.get("denied_connectors") or ())
        allowed = set(pol.get("allowed_connectors") or ())
        if connector_id in denied or (allowed and connector_id not in allowed):
            raise AppError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"Connector {connector_id!r} denied by OrgPolicy",
                details={"connector_id": connector_id},
            )
        if "denied_tools" in pol or "allowed_tools" in pol:
            ev = PolicyEvaluator(
                OrgPolicy(
                    **{k: v for k, v in pol.items() if k in OrgPolicy.model_fields}
                )
            )
            dec = ev.check_tool(connector_id)
            if not dec.allowed:
                raise AppError(ErrorCode.TOOL_POLICY_DENIED, dec.reason)

    def list_accounts(self, user_id: str) -> list[dict[str, Any]]:
        """Return all connector accounts owned by `user_id`."""
        return [
            dict(acc)
            for acc in self._accounts.values()
            if acc.get("user_id") == user_id
        ]

    def connect_account(
        self,
        *,
        user_id: str,
        connector_id: str,
        scopes: list[str],
        org_policy: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Validate OrgPolicy and register a connected account record."""
        self.assert_connector_allowed(connector_id, org_policy)
        acc_id = f"{user_id}:{connector_id}"
        rec: dict[str, Any] = {
            "account_id": acc_id,
            "user_id": user_id,
            "connector_id": connector_id,
            "scopes": sorted(set(scopes)),
            "status": "active",
        }
        self._accounts[acc_id] = rec
        return dict(rec)

    def revoke_account(self, *, user_id: str, account_id: str) -> bool:
        """Revoke and remove a user's connector account."""
        rec = self._accounts.get(account_id)
        if rec is None or rec.get("user_id") != user_id:
            return False
        del self._accounts[account_id]
        return True

    async def list_accounts_async(
        self, user_id: str, *, uow: Any | None = None
    ) -> list[dict[str, Any]]:
        """Return connector accounts from DB repository when available, else memory."""
        if uow is not None and getattr(uow, "session", None) is not None:
            repo = ConnectorRepository(uow.session)
            rows = await repo.list_accounts("user", user_id)
            return [
                {
                    "account_id": str(r.id),
                    "user_id": str(r.owner_id),
                    "connector_id": str(r.connector_id),
                    "scopes": list(getattr(r, "scopes", ()) or ()),
                    "status": str(r.status),
                }
                for r in rows
            ]
        return self.list_accounts(user_id)

    async def connect_account_async(
        self,
        *,
        user_id: str,
        connector_id: str,
        scopes: list[str],
        org_policy: dict[str, Any] | None = None,
        uow: Any | None = None,
    ) -> dict[str, Any]:
        """Validate OrgPolicy and persist connector account to DB or memory."""
        if uow is not None and getattr(uow, "session", None) is not None:
            self.assert_connector_allowed(connector_id, org_policy)
            repo = ConnectorRepository(uow.session)
            row = await repo.create_account(
                owner_type="user",
                owner_id=user_id,
                connector_id=connector_id,
                scopes=scopes,
            )
            return {
                "account_id": str(row.id),
                "user_id": str(row.owner_id),
                "connector_id": str(row.connector_id),
                "scopes": list(getattr(row, "scopes", ()) or ()),
                "status": str(row.status),
            }
        return self.connect_account(
            user_id=user_id,
            connector_id=connector_id,
            scopes=scopes,
            org_policy=org_policy,
        )

    async def revoke_account_async(
        self, *, user_id: str, account_id: str, uow: Any | None = None
    ) -> bool:
        """Revoke a user's connector account in DB or memory."""
        if uow is not None and getattr(uow, "session", None) is not None:
            repo = ConnectorRepository(uow.session)
            row = await repo.get(account_id)
            if row is None or str(row.owner_id) != user_id:
                return False
            return await repo.revoke_account(account_id)
        return self.revoke_account(user_id=user_id, account_id=account_id)
