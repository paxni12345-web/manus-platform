"""Notion Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.notion.auth import (
    ALL_NOTION_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.notion.client import NotionClient
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], NotionClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "notion_search": "Search Notion pages and databases.",
    "notion_read_page": "Read a Notion page by ID.",
    "notion_query_database": "Query items in a Notion database.",
    "notion_create_page": "Create a new Notion page.",
    "notion_update_page": "Update an existing Notion page.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "notion_search": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "page_size": {"type": "integer"}},
        "required": ["query"],
    },
    "notion_read_page": {
        "type": "object",
        "properties": {"page_id": {"type": "string"}},
        "required": ["page_id"],
    },
    "notion_query_database": {
        "type": "object",
        "properties": {
            "database_id": {"type": "string"},
            "filter": {"type": "object"},
            "page_size": {"type": "integer"},
        },
        "required": ["database_id"],
    },
    "notion_create_page": {
        "type": "object",
        "properties": {
            "parent_id": {"type": "string"},
            "title": {"type": "string"},
            "parent_type": {"type": "string"},
            "properties": {"type": "object"},
        },
        "required": ["parent_id", "title"],
    },
    "notion_update_page": {
        "type": "object",
        "properties": {
            "page_id": {"type": "string"},
            "properties": {"type": "object"},
            "archived": {"type": "boolean"},
        },
        "required": ["page_id"],
    },
}


class NotionConnector(Connector):
    """SaaS connector for Notion."""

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
        """Return immutable Notion connector specification."""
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
            name="Notion",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_NOTION_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> NotionClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return NotionClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Notion ConnectorToolDef list bound to the given account."""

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
        self, client: NotionClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name == "notion_search":
            pages = await client.search(
                str(args["query"]), page_size=int(args.get("page_size", 20))
            )
            return [p.model_dump() for p in pages]
        if tool_name == "notion_read_page":
            page = await client.read_page(str(args["page_id"]))
            return page.model_dump()
        if tool_name == "notion_query_database":
            pages = await client.query_database(
                str(args["database_id"]),
                filter_obj=args.get("filter"),
                page_size=int(args.get("page_size", 50)),
            )
            return [p.model_dump() for p in pages]
        if tool_name == "notion_create_page":
            page = await client.create_page(
                parent_id=str(args["parent_id"]),
                title=str(args["title"]),
                parent_type=str(args.get("parent_type", "page_id")),
                properties=args.get("properties"),
            )
            return page.model_dump()
        if tool_name == "notion_update_page":
            page = await client.update_page(
                page_id=str(args["page_id"]),
                properties=args.get("properties"),
                archived=args.get("archived"),
            )
            return page.model_dump()
        raise ValueError(f"Unknown Notion tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify Notion credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.get_bot_user()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["NotionConnector"]
