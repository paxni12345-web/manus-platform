"""GitHub Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.github.auth import (
    ALL_GITHUB_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.github.client import GitHubClient
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], GitHubClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "gh_search_code": "Search code across GitHub repositories.",
    "gh_read_file": "Read a file from a GitHub repository.",
    "gh_list_issues": "List issues in a GitHub repository.",
    "gh_list_prs": "List pull requests in a GitHub repository.",
    "gh_create_issue": "Create a new GitHub issue.",
    "gh_comment": "Add a comment to a GitHub issue or pull request.",
    "gh_create_pr": "Create a pull request in a GitHub repository.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "gh_search_code": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "per_page": {"type": "integer"}},
        "required": ["query"],
    },
    "gh_read_file": {
        "type": "object",
        "properties": {
            "repo": {"type": "string"},
            "path": {"type": "string"},
            "ref": {"type": "string"},
        },
        "required": ["repo", "path"],
    },
    "gh_list_issues": {
        "type": "object",
        "properties": {
            "repo": {"type": "string"},
            "state": {"type": "string"},
            "per_page": {"type": "integer"},
        },
        "required": ["repo"],
    },
    "gh_list_prs": {
        "type": "object",
        "properties": {
            "repo": {"type": "string"},
            "state": {"type": "string"},
            "per_page": {"type": "integer"},
        },
        "required": ["repo"],
    },
    "gh_create_issue": {
        "type": "object",
        "properties": {
            "repo": {"type": "string"},
            "title": {"type": "string"},
            "body": {"type": "string"},
        },
        "required": ["repo", "title"],
    },
    "gh_comment": {
        "type": "object",
        "properties": {
            "repo": {"type": "string"},
            "issue_number": {"type": "integer"},
            "body": {"type": "string"},
        },
        "required": ["repo", "issue_number", "body"],
    },
    "gh_create_pr": {
        "type": "object",
        "properties": {
            "repo": {"type": "string"},
            "title": {"type": "string"},
            "head": {"type": "string"},
            "base": {"type": "string"},
            "body": {"type": "string"},
        },
        "required": ["repo", "title", "head", "base"],
    },
}


class GitHubConnector(Connector):
    """SaaS connector for GitHub."""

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
        """Return immutable GitHub connector specification."""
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
            name="GitHub",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_GITHUB_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> GitHubClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return GitHubClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build GitHub ConnectorToolDef list bound to the given account."""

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
        self, client: GitHubClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name == "gh_search_code":
            matches = await client.search_code(
                str(args["query"]), per_page=int(args.get("per_page", 20))
            )
            return [m.model_dump() for m in matches]
        if tool_name == "gh_read_file":
            f = await client.read_file(
                str(args["repo"]), str(args["path"]), ref=args.get("ref")
            )
            return f.model_dump()
        if tool_name == "gh_list_issues":
            issues = await client.list_issues(
                str(args["repo"]),
                state=str(args.get("state", "open")),
                per_page=int(args.get("per_page", 30)),
            )
            return [i.model_dump() for i in issues]
        if tool_name == "gh_list_prs":
            prs = await client.list_prs(
                str(args["repo"]),
                state=str(args.get("state", "open")),
                per_page=int(args.get("per_page", 30)),
            )
            return [p.model_dump() for p in prs]
        if tool_name == "gh_create_issue":
            issue = await client.create_issue(
                repo=str(args["repo"]),
                title=str(args["title"]),
                body=str(args.get("body", "")),
            )
            return issue.model_dump()
        if tool_name == "gh_comment":
            c = await client.comment_issue(
                repo=str(args["repo"]),
                issue_number=int(args["issue_number"]),
                body=str(args["body"]),
            )
            return c.model_dump()
        if tool_name == "gh_create_pr":
            pr = await client.create_pr(
                repo=str(args["repo"]),
                title=str(args["title"]),
                head=str(args["head"]),
                base=str(args["base"]),
                body=str(args.get("body", "")),
            )
            return pr.model_dump()
        raise ValueError(f"Unknown GitHub tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify GitHub credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.get_user()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["GitHubConnector"]
