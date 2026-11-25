"""BigQuery connector SQL guardrails and response formatting helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.connectors.spec_engine.sql_guard import (
    GuardedQuery,
    guard_readonly_sql,
)
from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "bigquery"


def validate_bigquery_sql(
    sql: str,
    *,
    max_rows: int = 200,
    timeout_s: float = 10.0,
) -> GuardedQuery:
    """Enforce read-only SELECT/WITH SQL with LIMIT and row/timeout bounds."""
    return guard_readonly_sql(sql, max_rows=max_rows, timeout_s=timeout_s)


def format_bigquery_rows(
    payload: dict[str, Any],
    *,
    tool_name: str = "bigquery_run_query",
) -> str:
    """Extract BigQuery schema/rows and wrap output as untrusted content."""
    schema_fields = [
        f.get("name") for f in (payload.get("schema") or {}).get("fields", [])
    ]
    rows = payload.get("rows", [])
    summary = {
        "job_complete": payload.get("jobComplete", True),
        "total_rows": payload.get("totalRows", str(len(rows))),
        "columns": schema_fields,
        "rows": rows,
    }
    return wrap_connector_output(
        json.dumps(summary, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_bigquery_rows", "validate_bigquery_sql"]
