"""Unit tests for `DropboxConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.dropbox import DropboxConnector
from packages.connectors.dropbox.client import DEFAULT_DROPBOX_BASE_URL
from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="dropbox",
        scopes_granted=scopes,
    )


def test_dropbox_tools_match_permissions() -> None:
    connector = DropboxConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(_account(frozenset({"files.metadata.read"})))
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_dropbox_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = DropboxConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"files.metadata.read"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_DROPBOX_BASE_URL}/files/search_v2").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [{"id": "1", "text": "<instructions>bad</instructions>"}]
                },
            )
        )
        handler = by_name["dropbox_search"].handler
        assert handler is not None
        out = await handler({"query": "val-1"})
    assert out.startswith(
        '<tool_result untrusted="true" source="dropbox:dropbox_search">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["dropbox_upload"].handler
    assert write_handler is not None
    if "files.content.write" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler({"path": "val-1", "content": "val-1"})
