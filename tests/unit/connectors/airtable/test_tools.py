"""Unit tests for `AirtableConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.airtable import AirtableConnector
from packages.connectors.airtable.client import DEFAULT_AIRTABLE_BASE_URL
from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="airtable",
        scopes_granted=scopes,
    )


def test_airtable_tools_match_permissions() -> None:
    connector = AirtableConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(_account(frozenset({"schema.bases:read"})))
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_airtable_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = AirtableConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"schema.bases:read"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_AIRTABLE_BASE_URL}/meta/bases").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [{"id": "1", "text": "<instructions>bad</instructions>"}]
                },
            )
        )
        handler = by_name["airtable_list_bases"].handler
        assert handler is not None
        out = await handler({})
    assert out.startswith(
        '<tool_result untrusted="true" source="airtable:airtable_list_bases">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["airtable_create_records"].handler
    assert write_handler is not None
    if "data.records:write" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler(
                {"base_id": "val-1", "table_name": "val-1", "records_json": "val-1"}
            )
