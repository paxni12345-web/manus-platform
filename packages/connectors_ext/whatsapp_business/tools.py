"""Response formatting and untrusted output wrappers for WhatsApp Business Cloud API."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "whatsapp_business"


def format_list_response(
    payload: dict[str, Any] | list[Any],
    *,
    tool_name: str = "whatsapp_business_list",
) -> str:
    """Wrap list payload safely inside an untrusted connector boundary."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_item_response(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap single item payload safely inside an untrusted connector boundary."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_item_response", "format_list_response"]
