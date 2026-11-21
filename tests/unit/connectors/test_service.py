"""Unit tests for `packages.connectors.service`."""

from __future__ import annotations

import pytest

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError
from packages.connectors.registry import ConnectorRegistry
from packages.connectors.service import ConnectorService
from packages.contracts.common import new_ulid
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
)
from packages.contracts.tool import RiskLevel


class _ServiceStubConnector(Connector):
    @property
    def spec(self) -> ConnectorSpec:
        return ConnectorSpec(
            id="gmail",
            name="Gmail",
            auth_type=ConnectorAuthType.oauth2,
            scopes=frozenset({"gmail.readonly"}),
        )

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        async def _search(args: dict[str, object]) -> str:
            return "hits"

        return [
            ConnectorToolDef(
                name="gmail_search",
                description="Search Gmail",
                input_schema={"type": "object"},
                risk=RiskLevel.low,
                required_scopes=frozenset({"gmail.readonly"}),
                handler=_search,
            )
        ]

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        return True


def test_connector_service_requires_account_and_builds_tools() -> None:
    reg = ConnectorRegistry([_ServiceStubConnector()])
    svc = ConnectorService(reg)
    uid = new_ulid()

    with pytest.raises(AuthRequiredError):
        svc.build_task_tools(owner_id=uid, connector_ids=["gmail"])

    acct = svc.link_account(
        owner_id=uid, connector_id="gmail", scopes_granted=["gmail.readonly"]
    )
    assert len(svc.list_accounts(uid)) == 1
    tools = svc.build_task_tools(owner_id=uid, connector_ids=["gmail"])
    assert [t.spec.name for t in tools] == ["gmail_search"]

    assert svc.unlink_account(acct.id, owner_id=uid) is True
    assert svc.list_accounts(uid) == []
