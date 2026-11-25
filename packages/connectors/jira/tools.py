"""Jira Cloud connector implementation and tool definitions."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.jira.auth import ALL_SCOPES, CONNECTOR_ID, check_tool_scope
from packages.connectors.jira.client import JiraClient
from packages.connectors.jira.schemas import normalize_jira_item
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], JiraClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "jira_search": "Search Jira issues with JQL query.",
    "jira_get_issue": "Fetch a single Jira issue by key.",
    "jira_create_issue": "Create a new Jira issue in a project.",
    "jira_transition": "Transition a Jira issue to a new workflow status.",
    "jira_comment": "Post a comment on a Jira issue.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "jira_search": {
        "type": "object",
        "properties": {"jql": {"type": "string"}, "max_results": {"type": "integer"}},
        "required": ["jql"],
    },
    "jira_get_issue": {
        "type": "object",
        "properties": {"issue_key": {"type": "string"}},
        "required": ["issue_key"],
    },
    "jira_create_issue": {
        "type": "object",
        "properties": {
            "project_key": {"type": "string"},
            "summary": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["project_key", "summary"],
    },
    "jira_transition": {
        "type": "object",
        "properties": {
            "issue_key": {"type": "string"},
            "transition_id": {"type": "string"},
        },
        "required": ["issue_key", "transition_id"],
    },
    "jira_comment": {
        "type": "object",
        "properties": {"issue_key": {"type": "string"}, "body": {"type": "string"}},
        "required": ["issue_key", "body"],
    },
}

_TOOL_ROUTES: dict[str, tuple[str, str, str]] = {
    "jira_search": ("GET", "search", "list"),
    "jira_get_issue": ("GET", "issue/{issue_key}", "object"),
    "jira_create_issue": ("POST", "issue", "object"),
    "jira_transition": ("POST", "issue/{issue_key}/transitions", "object"),
    "jira_comment": ("POST", "issue/{issue_key}/comment", "object"),
}


class JiraConnector(Connector):
    """SaaS connector for Jira Cloud."""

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
        """Return immutable Jira Cloud connector specification."""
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
            name="Jira Cloud",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> JiraClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return JiraClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Jira Cloud `ConnectorToolDef` entries bound to `account`."""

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
        self, client: JiraClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name not in _TOOL_ROUTES:
            raise ValueError(f"Unknown Jira Cloud tool: {tool_name}")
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
        return normalize_jira_item(data).model_dump()

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify credentials and Jira Cloud API connectivity."""
        client = self._get_client(account)
        try:
            await client.healthcheck()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["JiraConnector"]
