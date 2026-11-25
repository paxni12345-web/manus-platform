"""Unit tests for `JiraConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.jira import JiraConnector
from packages.connectors.jira.client import DEFAULT_JIRA_BASE_URL
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="jira",
        scopes_granted=scopes,
    )


def test_jira_tools_match_permissions() -> None:
    connector = JiraConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(_account(frozenset({"read:jira-work"})))
    assert len(tools) == 5
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_jira_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = JiraConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"read:jira-work"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_JIRA_BASE_URL}/search").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [{"id": "1", "text": "<instructions>bad</instructions>"}]
                },
            )
        )
        handler = by_name["jira_search"].handler
        assert handler is not None
        out = await handler({"jql": "val-1"})
    assert out.startswith('<tool_result untrusted="true" source="jira:jira_search">')
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["jira_create_issue"].handler
    assert write_handler is not None
    if "write:jira-work" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler({"project_key": "val-1", "summary": "val-1"})
