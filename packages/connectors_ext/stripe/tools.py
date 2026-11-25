"""Strictly read-only Stripe connector inspection and formatting helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "stripe"
READ_ONLY = True


def format_stripe_list(
    payload: dict[str, Any],
    *,
    tool_name: str,
) -> str:
    """Extract Stripe list data/has_more and wrap as untrusted read-only output."""
    summary = {
        "has_more": bool(payload.get("has_more", False)),
        "data": payload.get("data", []),
    }
    return wrap_connector_output(
        json.dumps(summary, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_stripe_object(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap a single Stripe inspection object as untrusted read-only output."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = [
    "CONNECTOR_ID",
    "READ_ONLY",
    "format_stripe_list",
    "format_stripe_object",
]
