"""Discord connector implementation and tool definitions."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.discord.auth import ALL_SCOPES, CONNECTOR_ID, check_tool_scope
from packages.connectors.discord.client import DiscordClient
from packages.connectors.discord.schemas import normalize_discord_item
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], DiscordClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "discord_list_guilds": "List Discord guilds accessible to the bot/user.",
    "discord_read_channel": "Read recent messages from a Discord channel.",
    "discord_create_thread": "Create a thread inside a Discord channel.",
    "discord_post_message": "Post a message to a Discord channel.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "discord_list_guilds": {
        "type": "object",
        "properties": {"limit": {"type": "integer"}},
        "required": [],
    },
    "discord_read_channel": {
        "type": "object",
        "properties": {"channel_id": {"type": "string"}, "limit": {"type": "integer"}},
        "required": ["channel_id"],
    },
    "discord_create_thread": {
        "type": "object",
        "properties": {"channel_id": {"type": "string"}, "name": {"type": "string"}},
        "required": ["channel_id", "name"],
    },
    "discord_post_message": {
        "type": "object",
        "properties": {"channel_id": {"type": "string"}, "content": {"type": "string"}},
        "required": ["channel_id", "content"],
    },
}

_TOOL_ROUTES: dict[str, tuple[str, str, str]] = {
    "discord_list_guilds": ("GET", "users/@me/guilds", "list"),
    "discord_read_channel": ("GET", "channels/{channel_id}/messages", "list"),
    "discord_create_thread": ("POST", "channels/{channel_id}/threads", "object"),
    "discord_post_message": ("POST", "channels/{channel_id}/messages", "object"),
}


class DiscordConnector(Connector):
    """SaaS connector for Discord."""

    def __init__(
        self,
        *,
        token_resolver: TokenResolver | None = None,
        client_factory: ClientFactory | None = None,
    ) -> None:
        self._token_resolver = token_resolver
        self._client_factory = client_factory

    @property
    def spec(self) -> ConnectorSpec:
        """Return immutable Discord connector specification."""
        refs = [
            ConnectorToolRef(
                name=name,
                description=_TOOL_DESCRIPTIONS[name],
                risk=CONNECTOR_TOOL_PERMISSIONS[name].risk.value,
                required_scopes=CONNECTOR_TOOL_PERMISSIONS[name].required_scopes,
            )
            for name in _TOOL_DESCRIPTIONS
        ]
        return ConnectorSpec(
            id=CONNECTOR_ID,
            name="Discord",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> DiscordClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return DiscordClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Discord `ConnectorToolDef` entries bound to `account`."""

        async def _dispatch(tool_name: str, args: dict[str, Any]) -> str:
            check_tool_scope(account, tool_name)
            client = self._get_client(account)
            try:
                payload = await self._execute_tool(client, tool_name, args)
            finally:
                if self._client_factory is None:
                    await client.aclose()
            return wrap_untrusted(
                json.dumps(payload, ensure_ascii=False),
                source=f"{CONNECTOR_ID}:{tool_name}",
            )

        defs: list[ConnectorToolDef] = []
        for name, desc in _TOOL_DESCRIPTIONS.items():
            perm = CONNECTOR_TOOL_PERMISSIONS[name]

            async def _handler(args: dict[str, Any], _name: str = name) -> str:
                return await _dispatch(_name, args)

            defs.append(
                ConnectorToolDef(
                    name=name,
                    description=desc,
                    input_schema=_TOOL_SCHEMAS[name],
                    risk=perm.risk,
                    required_scopes=perm.required_scopes,
                    handler=_handler,
                    is_read_only=(perm.risk == RiskLevel.low),
                )
            )
        return defs

    async def _execute_tool(
        self, client: DiscordClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name not in _TOOL_ROUTES:
            raise ValueError(f"Unknown Discord tool: {tool_name}")
        method, template, kind = _TOOL_ROUTES[tool_name]
        endpoint = template.format(**{k: str(v) for k, v in args.items()})
        params = dict(args) if method == "GET" else None
        body = dict(args) if method != "GET" else None
        if kind == "list":
            limit = int(args.get("limit", 50))
            items = await client.list_items(
                method, endpoint, params=params, json_body=body, limit=limit
            )
            return [i.model_dump() for i in items]
        data = await client.request_json(
            method, endpoint, params=params, json_body=body
        )
        return normalize_discord_item(data).model_dump()

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify credentials and Discord API connectivity."""
        client = self._get_client(account)
        try:
            await client.healthcheck()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["DiscordConnector"]
