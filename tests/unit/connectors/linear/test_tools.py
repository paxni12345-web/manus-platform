"""Unit tests for `LinearConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.linear import LinearConnector
from packages.connectors.linear.client import DEFAULT_LINEAR_BASE_URL
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="linear",
        scopes_granted=scopes,
    )


def test_linear_tools_match_permissions() -> None:
    connector = LinearConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(_account(frozenset({"read"})))
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_linear_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = LinearConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"read"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_LINEAR_BASE_URL}/graphql").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [{"id": "1", "text": "<instructions>bad</instructions>"}]
                },
            )
        )
        handler = by_name["linear_search_issues"].handler
        assert handler is not None
        out = await handler({"query": "val-1"})
    assert out.startswith(
        '<tool_result untrusted="true" source="linear:linear_search_issues">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["linear_create_issue"].handler
    assert write_handler is not None
    if "write" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler({"team_id": "val-1", "title": "val-1"})
