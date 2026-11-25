"""PostgreSQL connector SQL guardrails and untrusted output helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.connectors.spec_engine.sql_guard import (
    GuardedQuery,
    guard_readonly_sql,
)
from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "postgres"


def validate_postgres_sql(
    sql: str,
    *,
    max_rows: int = 200,
    timeout_s: float = 10.0,
) -> GuardedQuery:
    """Validate that a PostgreSQL query is a single read-only SELECT/WITH statement."""
    return guard_readonly_sql(sql, max_rows=max_rows, timeout_s=timeout_s)


def format_postgres_rows(
    rows: list[dict[str, Any]],
    *,
    tool_name: str = "postgres_query",
) -> str:
    """Wrap PostgreSQL query result rows as untrusted tool output."""
    payload = {"row_count": len(rows), "rows": rows}
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_postgres_rows", "validate_postgres_sql"]
