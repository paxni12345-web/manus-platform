"""Unit tests for `packages.connectors.tool_factory`."""

from __future__ import annotations

import pytest

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.tool_factory import build_connector_tools
from packages.contracts.common import new_ulid
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
)
from packages.contracts.tool import RiskLevel


class _SampleConnector(Connector):
    @property
    def spec(self) -> ConnectorSpec:
        return ConnectorSpec(
            id="sample",
            name="Sample",
            auth_type=ConnectorAuthType.oauth2,
            scopes=frozenset({"read", "write"}),
        )

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        async def _read(args: dict[str, object]) -> str:
            return f"ok:{account.id}"

        async def _write(args: dict[str, object]) -> str:
            return "written"

        return [
            ConnectorToolDef(
                name="read",
                description="Read",
                input_schema={"type": "object"},
                risk=RiskLevel.low,
                required_scopes=frozenset({"read"}),
                handler=_read,
                is_read_only=True,
            ),
            ConnectorToolDef(
                name="write",
                description="Write",
                input_schema={"type": "object"},
                risk=RiskLevel.medium,
                required_scopes=frozenset({"write"}),
                handler=_write,
                is_read_only=False,
            ),
        ]

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        return True


@pytest.mark.asyncio
async def test_tool_factory_namespaces_isolates_owner_and_checks_scopes() -> None:
    owner_id = new_ulid()
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=owner_id,
        connector_id="sample",
        scopes_granted=frozenset({"read"}),
    )
    conn = _SampleConnector()

    with pytest.raises(PermissionError):
        build_connector_tools(connector=conn, account=acct, calling_owner_id=new_ulid())

    bound = build_connector_tools(
        connector=conn, account=acct, calling_owner_id=owner_id
    )
    assert [b.spec.name for b in bound] == ["sample_read", "sample_write"]
    assert await bound[0].handler({}) == f"ok:{acct.id}"

    with pytest.raises(ScopeInsufficientError):
        await bound[1].handler({})
