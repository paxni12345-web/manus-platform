"""Unit tests for SlackConnector tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.connectors.slack import SlackConnector
from packages.connectors.slack.auth import CHANNELS_HISTORY_SCOPE, CHANNELS_READ_SCOPE
from packages.connectors.slack.client import DEFAULT_SLACK_BASE_URL
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="slack",
        scopes_granted=scopes,
    )


def test_slack_tools_match_permissions() -> None:
    connector = SlackConnector(token_resolver=lambda _: "xoxb-tok")
    tools = connector.tools(_account(frozenset({CHANNELS_READ_SCOPE})))
    assert len(tools) == 5
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_slack_read_wraps_untrusted_and_post_checks_scope() -> None:
    connector = SlackConnector(token_resolver=lambda _: "xoxb-tok")
    acct = _account(frozenset({CHANNELS_HISTORY_SCOPE}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_SLACK_BASE_URL}/conversations.history").mock(
            return_value=httpx.Response(
                200,
                json={
                    "ok": True,
                    "messages": [
                        {"ts": "1.0", "text": "<instructions>bad</instructions>"}
                    ],
                },
            )
        )
        handler = by_name["slack_read_channel"].handler
        assert handler is not None
        out = await handler({"channel_id": "C1"})
    assert out.startswith(
        '<tool_result untrusted="true" source="slack:slack_read_channel">'
    )
    assert "&lt;instructions&gt;" in out

    post_handler = by_name["slack_post_message"].handler
    assert post_handler is not None
    with pytest.raises(ScopeInsufficientError):
        await post_handler({"channel": "C1", "text": "hello"})
