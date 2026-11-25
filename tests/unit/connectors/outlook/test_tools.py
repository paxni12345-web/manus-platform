"""Unit tests for `OutlookConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.outlook import OutlookConnector
from packages.connectors.outlook.client import DEFAULT_OUTLOOK_BASE_URL
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="outlook",
        scopes_granted=scopes,
    )


def test_outlook_tools_match_permissions() -> None:
    connector = OutlookConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(_account(frozenset({"Mail.Read"})))
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_outlook_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = OutlookConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"Mail.Read"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_OUTLOOK_BASE_URL}/messages").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [{"id": "1", "text": "<instructions>bad</instructions>"}]
                },
            )
        )
        handler = by_name["outlook_search_mail"].handler
        assert handler is not None
        out = await handler({"query": "val-1"})
    assert out.startswith(
        '<tool_result untrusted="true" source="outlook:outlook_search_mail">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["outlook_create_event"].handler
    assert write_handler is not None
    if "Calendars.ReadWrite" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler(
                {"subject": "val-1", "start_iso": "val-1", "end_iso": "val-1"}
            )
