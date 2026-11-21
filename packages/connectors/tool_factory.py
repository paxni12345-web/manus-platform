"""Convert ConnectorToolDef items into namespaced, account-bound ToolSpecs.

Callers: ConnectorService and MCP adapter.
Constraints: Rejects cross-user account invocation and checks granted scopes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from packages.connectors.audit import ConnectorAuditLogger
from packages.connectors.base import Connector, ConnectorToolDef, ToolHandler
from packages.connectors.cache import ConnectorReadCache
from packages.connectors.errors import ScopeInsufficientError
from packages.contracts.connector import ConnectorAccount
from packages.contracts.tool import ToolSpec


@dataclass(frozen=True, slots=True)
class BoundConnectorTool:
    """Executable ToolSpec paired with an account-isolated async handler."""

    spec: ToolSpec
    handler: ToolHandler
    account_id: str
    owner_id: str


def build_connector_tools(
    *,
    connector: Connector,
    account: ConnectorAccount,
    calling_owner_id: str,
    cache: ConnectorReadCache | None = None,
    audit_logger: ConnectorAuditLogger | None = None,
) -> list[BoundConnectorTool]:
    """Build namespaced ToolSpecs and bound handlers for an active account."""
    if account.owner_id != calling_owner_id:
        raise PermissionError(
            f"Account {account.id!r} does not belong to owner {calling_owner_id!r}"
        )

    bound: list[BoundConnectorTool] = []
    seen_names: set[str] = set()
    for tool_def in connector.tools(account):
        name = _namespace_name(connector.spec.id, tool_def.name)
        if name in seen_names:
            raise ValueError(f"Duplicate connector tool name: {name!r}")
        seen_names.add(name)

        spec = ToolSpec(
            name=name,
            description=tool_def.description,
            json_schema=tool_def.input_schema,
            risk=tool_def.risk,
            read_only=tool_def.is_read_only,
            connector_id=connector.spec.id,
            required_scopes=sorted(tool_def.required_scopes),
        )
        handler = _wrap_handler(
            connector_id=connector.spec.id,
            account=account,
            tool_def=tool_def,
            tool_name=name,
            cache=cache,
            audit_logger=audit_logger,
        )
        bound.append(
            BoundConnectorTool(
                spec=spec,
                handler=handler,
                account_id=account.id,
                owner_id=account.owner_id,
            )
        )
    return bound


def _namespace_name(connector_id: str, raw_name: str) -> str:
    prefix = f"{connector_id}_"
    if raw_name.startswith(prefix) or raw_name.startswith(
        ("gmail_", "gcal_", "gdrive_", "slack_", "gh_", "notion_", "line_")
    ):
        return raw_name
    return f"{prefix}{raw_name}"


def _wrap_handler(
    *,
    connector_id: str,
    account: ConnectorAccount,
    tool_def: ConnectorToolDef,
    tool_name: str,
    cache: ConnectorReadCache | None,
    audit_logger: ConnectorAuditLogger | None,
) -> ToolHandler:
    async def _invoke(args: dict[str, Any]) -> str:
        missing = tool_def.required_scopes - account.scopes_granted
        if missing:
            raise ScopeInsufficientError(connector_id, missing)

        if tool_def.is_read_only and cache is not None:
            cached = cache.get(account.id, tool_name, args)
            if cached is not None:
                return cached

        if tool_def.handler is None:
            raise RuntimeError(f"Tool {tool_name!r} has no bound handler")
        result = await tool_def.handler(args)

        if tool_def.is_read_only and cache is not None:
            cache.set(account.id, tool_name, args, result)
        elif not tool_def.is_read_only:
            if cache is not None:
                cache.invalidate_account(account.id)
            if audit_logger is not None:
                target = str(
                    args.get("to")
                    or args.get("channel")
                    or args.get("repo")
                    or args.get("page_id")
                    or "unknown"
                )
                payload_bytes = len(json.dumps(args, default=str).encode("utf-8"))
                audit_logger.record(
                    actor_id=account.owner_id,
                    account_id=account.id,
                    connector_id=connector_id,
                    tool_name=tool_name,
                    target=target,
                    payload_bytes=payload_bytes,
                )
        return result

    return _invoke


__all__ = ["BoundConnectorTool", "build_connector_tools"]
