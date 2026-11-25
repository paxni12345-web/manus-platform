"""Linear connector implementation and tool definitions."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.linear.auth import ALL_SCOPES, CONNECTOR_ID, check_tool_scope
from packages.connectors.linear.client import LinearClient
from packages.connectors.linear.schemas import normalize_linear_item
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], LinearClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "linear_search_issues": "Search Linear issues by query string.",
    "linear_create_issue": "Create a new issue in a Linear team.",
    "linear_update_issue": "Update fields on an existing Linear issue.",
    "linear_comment": "Add a comment to a Linear issue.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "linear_search_issues": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
        "required": ["query"],
    },
    "linear_create_issue": {
        "type": "object",
        "properties": {
            "team_id": {"type": "string"},
            "title": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["team_id", "title"],
    },
    "linear_update_issue": {
        "type": "object",
        "properties": {
            "issue_id": {"type": "string"},
            "title": {"type": "string"},
            "state_id": {"type": "string"},
        },
        "required": ["issue_id"],
    },
    "linear_comment": {
        "type": "object",
        "properties": {"issue_id": {"type": "string"}, "body": {"type": "string"}},
        "required": ["issue_id", "body"],
    },
}

_TOOL_ROUTES: dict[str, tuple[str, str, str]] = {
    "linear_search_issues": ("POST", "graphql", "list"),
    "linear_create_issue": ("POST", "graphql", "object"),
    "linear_update_issue": ("POST", "graphql", "object"),
    "linear_comment": ("POST", "graphql", "object"),
}


class LinearConnector(Connector):
    """SaaS connector for Linear."""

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
        """Return immutable Linear connector specification."""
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
            name="Linear",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> LinearClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return LinearClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Linear `ConnectorToolDef` entries bound to `account`."""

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
        self, client: LinearClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name not in _TOOL_ROUTES:
            raise ValueError(f"Unknown Linear tool: {tool_name}")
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
        return normalize_linear_item(data).model_dump()

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify credentials and Linear API connectivity."""
        client = self._get_client(account)
        try:
            await client.healthcheck()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["LinearConnector"]
