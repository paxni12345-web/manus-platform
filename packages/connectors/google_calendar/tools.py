"""Google Calendar Connector implementation and tool definitions.

Callers: ConnectorRegistry, ConnectorService, and ToolFactory.
Constraints: Matches CONNECTOR_TOOL_PERMISSIONS; wraps all outputs via wrap_untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.errors import AuthRequiredError, ConnectorError
from packages.connectors.google_calendar.auth import (
    ALL_GCAL_SCOPES,
    CONNECTOR_ID,
    check_tool_scope,
)
from packages.connectors.google_calendar.client import GoogleCalendarClient
from packages.connectors.permissions import CONNECTOR_TOOL_PERMISSIONS
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_untrusted

ClientFactory = Callable[[ConnectorAccount], GoogleCalendarClient]
TokenResolver = Callable[[ConnectorAccount], str]

_TOOL_DESCRIPTIONS: dict[str, str] = {
    "gcal_list_events": "List Google Calendar events within an optional time range.",
    "gcal_find_free_time": "Find busy intervals on a Google Calendar.",
    "gcal_create_event": "Create a new Google Calendar event.",
    "gcal_update_event": "Update an existing Google Calendar event.",
    "gcal_delete_event": "Delete a Google Calendar event.",
}

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "gcal_list_events": {
        "type": "object",
        "properties": {
            "calendar_id": {"type": "string"},
            "time_min": {"type": "string"},
            "time_max": {"type": "string"},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 250},
        },
        "required": [],
    },
    "gcal_find_free_time": {
        "type": "object",
        "properties": {
            "calendar_id": {"type": "string"},
            "time_min": {"type": "string"},
            "time_max": {"type": "string"},
        },
        "required": ["time_min", "time_max"],
    },
    "gcal_create_event": {
        "type": "object",
        "properties": {
            "calendar_id": {"type": "string"},
            "summary": {"type": "string"},
            "start": {"type": "string"},
            "end": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["summary", "start", "end"],
    },
    "gcal_update_event": {
        "type": "object",
        "properties": {
            "calendar_id": {"type": "string"},
            "event_id": {"type": "string"},
            "summary": {"type": "string"},
            "start": {"type": "string"},
            "end": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["event_id"],
    },
    "gcal_delete_event": {
        "type": "object",
        "properties": {
            "calendar_id": {"type": "string"},
            "event_id": {"type": "string"},
        },
        "required": ["event_id"],
    },
}


class GoogleCalendarConnector(Connector):
    """SaaS connector for Google Calendar."""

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
        """Return immutable Google Calendar connector specification."""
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
            name="Google Calendar",
            auth_type=ConnectorAuthType.oauth2,
            scopes=ALL_GCAL_SCOPES,
            tools=refs,
        )

    def _get_client(self, account: ConnectorAccount) -> GoogleCalendarClient:
        if self._client_factory is not None:
            return self._client_factory(account)
        if self._token_resolver is not None:
            return GoogleCalendarClient(access_token=self._token_resolver(account))
        raise AuthRequiredError(CONNECTOR_ID)

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build Google Calendar ConnectorToolDef list bound to the given account."""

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
        self, client: GoogleCalendarClient, tool_name: str, args: dict[str, Any]
    ) -> Any:
        cal_id = str(args.get("calendar_id", "primary"))
        if tool_name == "gcal_list_events":
            items = await client.list_events(
                calendar_id=cal_id,
                time_min=args.get("time_min"),
                time_max=args.get("time_max"),
                max_results=int(args.get("max_results", 50)),
            )
            return [ev.model_dump() for ev in items]
        if tool_name == "gcal_find_free_time":
            busy = await client.find_free_time(
                calendar_id=cal_id,
                time_min=str(args["time_min"]),
                time_max=str(args["time_max"]),
            )
            return [b.model_dump() for b in busy]
        if tool_name == "gcal_create_event":
            ev = await client.create_event(
                calendar_id=cal_id,
                summary=str(args["summary"]),
                start=str(args["start"]),
                end=str(args["end"]),
                description=str(args.get("description", "")),
            )
            return ev.model_dump()
        if tool_name == "gcal_update_event":
            ev = await client.update_event(
                calendar_id=cal_id,
                event_id=str(args["event_id"]),
                summary=args.get("summary"),
                start=args.get("start"),
                end=args.get("end"),
                description=args.get("description"),
            )
            return ev.model_dump()
        if tool_name == "gcal_delete_event":
            return await client.delete_event(
                calendar_id=cal_id,
                event_id=str(args["event_id"]),
            )
        raise ValueError(f"Unknown Google Calendar tool: {tool_name}")

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify Google Calendar credentials and upstream API reachability."""
        client = self._get_client(account)
        try:
            await client.get_calendar()
            return True
        except ConnectorError:
            return False
        finally:
            if self._client_factory is None:
                await client.aclose()


__all__ = ["GoogleCalendarConnector"]
