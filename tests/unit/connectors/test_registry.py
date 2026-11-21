"""Unit tests for `packages.connectors.registry`."""

from __future__ import annotations

import pytest

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.registry import ConnectorRegistry, DuplicateConnectorError
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
)


class _StubConnector(Connector):
    def __init__(self, cid: str) -> None:
        self._cid = cid

    @property
    def spec(self) -> ConnectorSpec:
        return ConnectorSpec(
            id=self._cid, name=self._cid, auth_type=ConnectorAuthType.api_key
        )

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        return []

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        return True


def test_registry_rejects_duplicates_and_filters_enabled() -> None:
    reg = ConnectorRegistry([_StubConnector("gmail"), _StubConnector("slack")])
    with pytest.raises(DuplicateConnectorError):
        reg.register(_StubConnector("gmail"))

    enabled = reg.list_enabled(allowed_ids=["gmail", "slack"], denied_ids=["slack"])
    assert [c.spec.id for c in enabled] == ["gmail"]
