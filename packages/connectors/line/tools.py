"""LINE Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.line.auth import (
    ALL_LINE_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.line.client import LineClient
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], LineClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "line_get_profile": "Get a LINE user's profile by user ID.",
    "line_rich_menu_set": "Link a LINE rich menu to a user.",
    "line_push_message": "Send a LINE push message to a user or group.",
    "line_reply_message": "Reply to a LINE event using a reply token.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "line_get_profile": {
        "type": "object",
        "properties": {"user_id": {"type": "string"}},
        "required": ["user_id"],
    },
    "line_rich_menu_set": {
        "type": "object",
        "properties": {
            "user_id": {"type": "string"},
            "rich_menu_id": {"type": "string"},
        },
        "required": ["user_id", "rich_menu_id"],
    },
    "line_push_message": {
        "type": "object",
        "properties": {"to": {"type": "string"}, "text": {"type": "string"}},
        "required": ["to", "text"],
    },
    "line_reply_message": {
        "type": "object",
        "properties": {"reply_token": {"type": "string"}, "text": {"type": "string"}},
        "required": ["reply_token", "text"],
    },
}


class LineConnector(Connector):
    """SaaS connector for LINE."""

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
        """Return immutable LINE connector specification."""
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
            name="LINE",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_LINE_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> LineClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return LineClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build LINE ConnectorToolDef list bound to the given account."""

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
        self, client: LineClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name == "line_get_profile":
            prof = await client.get_profile(str(args["user_id"]))
            return prof.model_dump()
        if tool_name == "line_rich_menu_set":
            res = await client.set_rich_menu(
                user_id=str(args["user_id"]),
                rich_menu_id=str(args["rich_menu_id"]),
            )
            return res.model_dump()
        if tool_name == "line_push_message":
            res = await client.push_message(to=str(args["to"]), text=str(args["text"]))
            return res.model_dump()
        if tool_name == "line_reply_message":
            res = await client.reply_message(
                reply_token=str(args["reply_token"]), text=str(args["text"])
            )
            return res.model_dump()
        raise ValueError(f"Unknown LINE tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify LINE credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.get_bot_info()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["LineConnector"]
