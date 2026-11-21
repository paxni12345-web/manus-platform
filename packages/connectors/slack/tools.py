"""Slack Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.connectors.slack.auth import (
    ALL_SLACK_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.slack.client import SlackClient
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], SlackClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "slack_search": "Search Slack messages matching a query.",
    "slack_read_channel": "Read recent messages from a Slack channel.",
    "slack_list_channels": "List Slack channels in the workspace.",
    "slack_post_message": "Post a message to a Slack channel.",
    "slack_reply_thread": "Reply to a Slack message thread.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "slack_search": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "count": {"type": "integer", "minimum": 1, "maximum": 100},
        },
        "required": ["query"],
    },
    "slack_read_channel": {
        "type": "object",
        "properties": {
            "channel_id": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 200},
        },
        "required": ["channel_id"],
    },
    "slack_list_channels": {
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "minimum": 1, "maximum": 200},
        },
        "required": [],
    },
    "slack_post_message": {
        "type": "object",
        "properties": {
            "channel": {"type": "string"},
            "text": {"type": "string"},
        },
        "required": ["channel", "text"],
    },
    "slack_reply_thread": {
        "type": "object",
        "properties": {
            "channel": {"type": "string"},
            "thread_ts": {"type": "string"},
            "text": {"type": "string"},
        },
        "required": ["channel", "thread_ts", "text"],
    },
}


class SlackConnector(Connector):
    """SaaS connector for Slack."""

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
        """Return immutable Slack connector specification."""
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
            name="Slack",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_SLACK_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> SlackClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return SlackClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Slack ConnectorToolDef list bound to the given account."""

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
        self, client: SlackClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name == "slack_search":
            msgs = await client.search_messages(
                str(args["query"]), count=int(args.get("count", 20))
            )
            return [m.model_dump() for m in msgs]
        if tool_name == "slack_read_channel":
            msgs = await client.read_channel(
                str(args["channel_id"]), limit=int(args.get("limit", 50))
            )
            return [m.model_dump() for m in msgs]
        if tool_name == "slack_list_channels":
            chans = await client.list_channels(limit=int(args.get("limit", 50)))
            return [c.model_dump() for c in chans]
        if tool_name == "slack_post_message":
            res = await client.post_message(
                channel=str(args["channel"]), text=str(args["text"])
            )
            return res.model_dump()
        if tool_name == "slack_reply_thread":
            res = await client.post_message(
                channel=str(args["channel"]),
                text=str(args["text"]),
                thread_ts=str(args["thread_ts"]),
            )
            return res.model_dump()
        raise ValueError(f"Unknown Slack tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify Slack credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.auth_test()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["SlackConnector"]
