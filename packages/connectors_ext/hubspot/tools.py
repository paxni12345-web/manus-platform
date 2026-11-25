"""HubSpot CRM connector response formatting and untrusted output helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "hubspot"


def format_crm_list(
    payload: dict[str, Any],
    *,
    tool_name: str = "hubspot_list_contacts",
) -> str:
    """Extract HubSpot CRM results list and pagination cursor safely."""
    paging = payload.get("paging") or {}
    next_info = paging.get("next") or {}
    data = {
        "results": payload.get("results", []),
        "next_after": next_info.get("after"),
    }
    return wrap_connector_output(
        json.dumps(data, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_crm_object(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap a single HubSpot CRM object payload as untrusted output."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_crm_list", "format_crm_object"]
