"""Salesforce connector response, pagination, and output wrapping helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "salesforce"


def format_sobject_records(
    payload: dict[str, Any],
    *,
    tool_name: str = "salesforce_query_records",
) -> str:
    """Extract Salesforce records and wrap output as untrusted content."""
    records = payload.get("records", [])
    summary = {
        "total_size": payload.get("totalSize", len(records)),
        "done": payload.get("done", True),
        "next_records_url": payload.get("nextRecordsUrl"),
        "records": records,
    }
    return wrap_connector_output(
        json.dumps(summary, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_record_mutation(
    payload: dict[str, Any],
    *,
    tool_name: str,
) -> str:
    """Format a Salesforce create/update/delete response safely."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_record_mutation", "format_sobject_records"]
