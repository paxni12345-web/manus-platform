"""Google Drive Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.google_drive.auth import (
    ALL_GDRIVE_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.google_drive.client import GoogleDriveClient
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], GoogleDriveClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "gdrive_search": "Search Google Drive files using a Drive query.",
    "gdrive_read": "Read content of a Google Drive file by ID.",
    "gdrive_upload": "Create or upload a file in Google Drive.",
    "gdrive_move": "Move a Google Drive file to another folder.",
    "gdrive_share": "Share a Google Drive file with another user.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "gdrive_search": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "page_size": {"type": "integer", "minimum": 1, "maximum": 100},
        },
        "required": ["query"],
    },
    "gdrive_read": {
        "type": "object",
        "properties": {"file_id": {"type": "string"}},
        "required": ["file_id"],
    },
    "gdrive_upload": {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "mime_type": {"type": "string"},
            "parent_id": {"type": "string"},
        },
        "required": ["name"],
    },
    "gdrive_move": {
        "type": "object",
        "properties": {
            "file_id": {"type": "string"},
            "add_parents": {"type": "string"},
            "remove_parents": {"type": "string"},
        },
        "required": ["file_id", "add_parents"],
    },
    "gdrive_share": {
        "type": "object",
        "properties": {
            "file_id": {"type": "string"},
            "email": {"type": "string"},
            "role": {"type": "string"},
        },
        "required": ["file_id", "email"],
    },
}


class GoogleDriveConnector(Connector):
    """SaaS connector for Google Drive."""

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
        """Return immutable Google Drive connector specification."""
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
            name="Google Drive",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_GDRIVE_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> GoogleDriveClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return GoogleDriveClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Google Drive ConnectorToolDef list bound to the given account."""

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
        self, client: GoogleDriveClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        if tool_name == "gdrive_search":
            items = await client.search_files(
                str(args["query"]),
                page_size=int(args.get("page_size", 20)),
            )
            return [f.model_dump() for f in items]
        if tool_name == "gdrive_read":
            content = await client.read_file(str(args["file_id"]))
            return content.model_dump()
        if tool_name == "gdrive_upload":
            uploaded = await client.upload_file(
                name=str(args["name"]),
                mime_type=str(args.get("mime_type", "text/plain")),
                parent_id=args.get("parent_id"),
            )
            return uploaded.model_dump()
        if tool_name == "gdrive_move":
            moved = await client.move_file(
                file_id=str(args["file_id"]),
                add_parents=str(args["add_parents"]),
                remove_parents=str(args.get("remove_parents", "")),
            )
            return moved.model_dump()
        if tool_name == "gdrive_share":
            perm = await client.share_file(
                file_id=str(args["file_id"]),
                email=str(args["email"]),
                role=str(args.get("role", "reader")),
            )
            return perm.model_dump()
        raise ValueError(f"Unknown Google Drive tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify Google Drive credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.about()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["GoogleDriveConnector"]
