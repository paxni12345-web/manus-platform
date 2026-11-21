"""Gmail Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.gmail.auth import (
    ALL_GMAIL_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.gmail.client import GmailClient
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], GmailClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "gmail_search": "Search Gmail messages matching a query string.",
    "gmail_read": "Read a Gmail message by its message ID.",
    "gmail_attachment_download": "Download an attachment from a Gmail message.",
    "gmail_draft": "Create a Gmail draft email.",
    "gmail_label": "Add or remove labels on a Gmail message.",
    "gmail_send": "Send an email via Gmail.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "gmail_search": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 100},
        },
        "required": ["query"],
    },
    "gmail_read": {
        "type": "object",
        "properties": {"message_id": {"type": "string"}},
        "required": ["message_id"],
    },
    "gmail_attachment_download": {
        "type": "object",
        "properties": {
            "message_id": {"type": "string"},
            "attachment_id": {"type": "string"},
        },
        "required": ["message_id", "attachment_id"],
    },
    "gmail_draft": {
        "type": "object",
        "properties": {
            "to": {"type": "string"},
            "subject": {"type": "string"},
            "body": {"type": "string"},
        },
        "required": ["to", "subject", "body"],
    },
    "gmail_label": {
        "type": "object",
        "properties": {
            "message_id": {"type": "string"},
            "add_labels": {"type": "array", "items": {"type": "string"}},
            "remove_labels": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["message_id"],
    },
    "gmail_send": {
        "type": "object",
        "properties": {
            "to": {"type": "string"},
            "subject": {"type": "string"},
            "body": {"type": "string"},
        },
        "required": ["to", "subject", "body"],
    },
}


class GmailConnector(Connector):
    """SaaS connector for Gmail."""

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
        """Return immutable Gmail connector specification."""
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
            name="Gmail",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_GMAIL_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> GmailClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return GmailClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Gmail ConnectorToolDef list bound to the given account."""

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
        self, client: GmailClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name == "gmail_search":
            items = await client.search_messages(
                str(args["query"]),
                max_results=int(args.get("max_results", 20)),
            )
            return [m.model_dump() for m in items]
        if tool_name == "gmail_read":
            msg = await client.get_message(str(args["message_id"]))
            return msg.model_dump()
        if tool_name == "gmail_attachment_download":
            att = await client.download_attachment(
                str(args["message_id"]), str(args["attachment_id"])
            )
            return att.model_dump()
        if tool_name == "gmail_draft":
            draft = await client.create_draft(
                to=str(args["to"]),
                subject=str(args["subject"]),
                body=str(args["body"]),
            )
            return draft.model_dump()
        if tool_name == "gmail_label":
            msg = await client.modify_labels(
                str(args["message_id"]),
                add_labels=[str(x) for x in args.get("add_labels", [])],
                remove_labels=[str(x) for x in args.get("remove_labels", [])],
            )
            return msg.model_dump()
        if tool_name == "gmail_send":
            sent = await client.send_message(
                to=str(args["to"]),
                subject=str(args["subject"]),
                body=str(args["body"]),
            )
            return sent.model_dump()
        raise ValueError(f"Unknown Gmail tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify Gmail credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.get_profile()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["GmailConnector"]
