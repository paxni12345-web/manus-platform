"""API-to-Connectors bridge enforcing OrgPolicy allow/deny rules.

Callers: apps/api/routers/connectors.py and unit tests.
Constraints: ADR-013 compliant (never imports agent_core/tools/llm/context/sandbox).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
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
