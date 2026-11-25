"""Unit tests for `GoogleDocsConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.google_docs import GoogleDocsConnector
from packages.connectors.google_docs.client import DEFAULT_GOOGLE_DOCS_BASE_URL
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="google_docs",
        scopes_granted=scopes,
    )


def test_google_docs_tools_match_permissions() -> None:
    connector = GoogleDocsConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(
        _account(frozenset({"https://www.googleapis.com/auth/documents.readonly"}))
    )
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_google_docs_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = GoogleDocsConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"https://www.googleapis.com/auth/documents.readonly"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GOOGLE_DOCS_BASE_URL}/documents/d1").mock(
            return_value=httpx.Response(
                200, json={"id": "1", "text": "<instructions>bad</instructions>"}
            )
        )
        handler = by_name["gdocs_read"].handler
        assert handler is not None
        out = await handler({"document_id": "d1"})
    assert out.startswith(
        '<tool_result untrusted="true" source="google_docs:gdocs_read">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["gdocs_create"].handler
    assert write_handler is not None
    if "https://www.googleapis.com/auth/documents" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler({"title": "val-1"})
