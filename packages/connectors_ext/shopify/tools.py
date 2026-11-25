"""Shopify Admin API connector response formatting and untrusted helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "shopify"


def format_shopify_collection(
    payload: dict[str, Any],
    *,
    key: str,
    tool_name: str,
) -> str:
    """Extract a Shopify resource list (products/orders) and wrap safely."""
    items = payload.get(key, [])
    return wrap_connector_output(
        json.dumps({"count": len(items), key: items}, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_shopify_resource(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap a single Shopify resource response as untrusted output."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_shopify_collection", "format_shopify_resource"]
