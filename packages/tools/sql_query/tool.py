"""sql_query tool: read-only SQL over workspace CSV/XLSX/Parquet files.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Strictly blocks write/DDL/ATTACH/PRAGMA/COPY statements; caps rows.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Final

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.data_profile.tool import _load_rows
from packages.tools.sql_query.schema import TOOL_SPEC, SqlQueryArgs

_FORBIDDEN_SQL_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|"
    r"ATTACH|DETACH|PRAGMA|COPY|EXPORT|IMPORT|CALL|VACUUM|LOAD)\b",
    re.I,
)


def _validate_readonly_sql(query: str) -> str:
    cleaned = query.strip().rstrip(";").strip()
    if not cleaned:
        raise ValueError("SQL query must not be empty")
    if ";" in cleaned:
        raise ValueError("Multiple SQL statements are disallowed")
    if _FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("Write, DDL, or external ATTACH/COPY SQL commands are blocked")
    first_kw = cleaned.split(None, 1)[0].upper()
    if first_kw not in {"SELECT", "WITH", "EXPLAIN"}:
        raise ValueError("Only SELECT or WITH read-only queries are permitted")
    return cleaned


def _sanitize_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"
    return cleaned


def _load_into_sqlite(
    conn: sqlite3.Connection, table_name: str, file_path: Path
) -> None:
    headers, rows = _load_rows(file_path)
    if not headers:
        return
    cols_sql = ", ".join(f'"{_sanitize_ident(h)}"' for h in headers)
    conn.execute(f'CREATE TABLE "{table_name}" ({cols_sql})')
    placeholders = ", ".join("?" for _ in headers)
    norm_rows = [
        tuple(r[i] if i < len(r) else None for i in range(len(headers))) for r in rows
    ]
    conn.executemany(
        f'INSERT INTO "{table_name}" VALUES ({placeholders})',  # noqa: S608
        norm_rows,
    )


class SqlQueryTool(Tool):
    """Execute read-only SQL queries against workspace tabular files."""

    args_model = SqlQueryArgs
    args_schema = SqlQueryArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for sql_query."""
        return TOOL_SPEC

    async def run(self, args: SqlQueryArgs, ctx: ToolContext) -> ToolResult:
        """Validate read-only SQL, load workspace tables, execute, and cap rows."""
        try:
            sql = _validate_readonly_sql(args.query)
        except ValueError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.TOOL_POLICY_DENIED,
                    message=str(exc),
                    hint="Use a single SELECT or WITH query without write/ATTACH ops.",
                    retryable=False,
                ),
            )

        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        conn = sqlite3.connect(":memory:")
        try:
            for rel in args.files:
                file_path = resolve_in_workspace(rel, root)
                if not file_path.is_file():
                    return ToolResult(
                        ok=False,
                        error=ToolError(
                            code=ErrorCode.NOT_FOUND_FILE,
                            message=f"Dataset not found: {rel}",
                            retryable=False,
                        ),
                    )
                table_name = _sanitize_ident(file_path.stem)
                _load_into_sqlite(conn, table_name, file_path)

            cursor = conn.execute(sql)
            columns = [desc[0] for desc in (cursor.description or [])]
            fetched = cursor.fetchmany(args.max_rows + 1)
            truncated = len(fetched) > args.max_rows
            rows: list[list[Any]] = [list(r) for r in fetched[: args.max_rows]]
        except Exception as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"SQL execution error: {exc}",
                    retryable=False,
                ),
            )
        finally:
            conn.close()

        return ToolResult(
            ok=True,
            output={
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "truncated": truncated,
            },
        )
