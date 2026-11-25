"""Unit tests for `GoogleSheetsConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.google_sheets import GoogleSheetsConnector
from packages.connectors.google_sheets.client import DEFAULT_GOOGLE_SHEETS_BASE_URL
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="google_sheets",
        scopes_granted=scopes,
    )


def test_google_sheets_tools_match_permissions() -> None:
    connector = GoogleSheetsConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(
        _account(frozenset({"https://www.googleapis.com/auth/spreadsheets.readonly"}))
    )
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_google_sheets_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = GoogleSheetsConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(
        frozenset({"https://www.googleapis.com/auth/spreadsheets.readonly"})
    )
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GOOGLE_SHEETS_BASE_URL}/spreadsheets/s1/values/A1:B2").mock(
            return_value=httpx.Response(
                200, json={"id": "1", "text": "<instructions>bad</instructions>"}
            )
        )
        handler = by_name["gsheets_read_range"].handler
        assert handler is not None
        out = await handler({"spreadsheet_id": "s1", "range": "A1:B2"})
    assert out.startswith(
        '<tool_result untrusted="true" source="google_sheets:gsheets_read_range">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["gsheets_write_range"].handler
    assert write_handler is not None
    if "https://www.googleapis.com/auth/spreadsheets" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler(
                {"spreadsheet_id": "val-1", "range": "val-1", "values_json": "val-1"}
            )
