"""Unit tests for `packages.connectors.base`."""

from __future__ import annotations

import pytest

from packages.connectors.base import Connector, ConnectorToolDef
from packages.contracts.common import new_ulid
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
)
from packages.contracts.tool import RiskLevel


class _DummyConnector(Connector):
    @property
    def spec(self) -> ConnectorSpec:
        return ConnectorSpec(
            id="dummy",
            name="Dummy",
            auth_type=ConnectorAuthType.api_key,
            scopes=frozenset({"read"}),
        )

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        return [
            ConnectorToolDef(
                name="dummy_read",
                description="Read dummy item",
                input_schema={"type": "object", "properties": {}},
                risk=RiskLevel.low,
            )
        ]

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        return True


def test_abstract_connector_requires_methods() -> None:
    with pytest.raises(TypeError):
        Connector()  # type: ignore[abstract]

    conn = _DummyConnector()
    acct = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="dummy",
        scopes_granted=frozenset({"read"}),
    )
    assert conn.spec.id == "dummy"
    assert len(conn.tools(acct)) == 1
