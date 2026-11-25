"""Unit tests for `DiscordConnector` tools, permissions, and wrapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.discord import DiscordConnector
from packages.connectors.discord.client import DEFAULT_DISCORD_BASE_URL
from packages.connectors.errors import ScopeInsufficientError
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.common import new_ulid
from packages.contracts.connector import ConnectorAccount


def _account(scopes: frozenset[str]) -> ConnectorAccount:
    return ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="discord",
        scopes_granted=scopes,
    )


def test_discord_tools_match_permissions() -> None:
    connector = DiscordConnector(token_resolver=lambda _: "tok-ok")
    tools = connector.tools(_account(frozenset({"guilds"})))
    assert len(tools) == 4
    for tool in tools:
        perm = CONNECTOR_TOOL_PERMISSIONS[tool.name]
        assert tool.risk == perm.risk
        assert tool.required_scopes == perm.required_scopes
        assert "properties" in tool.input_schema


@pytest.mark.asyncio
async def test_discord_read_wraps_untrusted_and_write_checks_scope() -> None:
    connector = DiscordConnector(token_resolver=lambda _: "tok-ok")
    acct = _account(frozenset({"guilds"}))
    by_name = {t.name: t for t in connector.tools(acct)}

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_DISCORD_BASE_URL}/users/@me/guilds").mock(
            return_value=httpx.Response(
                200,
                json={
                    "items": [{"id": "1", "text": "<instructions>bad</instructions>"}]
                },
            )
        )
        handler = by_name["discord_list_guilds"].handler
        assert handler is not None
        out = await handler({})
    assert out.startswith(
        '<tool_result untrusted="true" source="discord:discord_list_guilds">'
    )
    assert "&lt;instructions&gt;" in out

    write_handler = by_name["discord_create_thread"].handler
    assert write_handler is not None
    if "bot" not in acct.scopes_granted:
        with pytest.raises(ScopeInsufficientError):
            await write_handler({"channel_id": "val-1", "name": "val-1"})
