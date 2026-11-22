"""Read-only SQL guard for mode=db spec-driven connectors.

Callers: SpecConnector (mode=db), db_driver_registry.
Constraints: Strictly allows single-statement SELECT or WITH ... SELECT; blocks
DDL/DML, multi-statement ';' chains, and enforces LIMIT, row cap, and timeout.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

_FORBIDDEN_KEYWORDS: Final[frozenset[str]] = frozenset(
    {
        "DROP",
        "INSERT",
        "UPDATE",
        "DELETE",
        "ALTER",
        "TRUNCATE",
        "GRANT",
        "REVOKE",
        "CREATE",
        "REPLACE",
        "MERGE",
        "CALL",
        "EXEC",
        "EXECUTE",
        "ATTACH",
        "DETACH",
        "PRAGMA",
        "COPY",
        "LOAD",
        "VACUUM",
        "REINDEX",
        "INTO",
    }
)

_LIMIT_RE: Final[re.Pattern[str]] = re.compile(r"\bLIMIT\s+(\d+)\s*$", re.IGNORECASE)


class SqlGuardError(ValueError):
    """Raised when a SQL query violates read-only or safety constraints."""


@dataclass(frozen=True, slots=True)
class GuardedQuery:
    """Validated, row-capped, timeout-bounded read-only SQL query."""

    sql: str
    max_rows: int
    timeout_s: float


def _tokenize_sql(sql: str) -> list[tuple[str, str]]:
    """Tokenize SQL into (kind, value) stripping comments and preserving literals."""
    tokens: list[tuple[str, str]] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            newline = sql.find("\n", i + 2)
            i = n if newline == -1 else newline + 1
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            end = sql.find("*/", i + 2)
            if end == -1:
                raise SqlGuardError("Unterminated SQL block comment")
            i = end + 2
            continue
        if ch in {"'", '"', "`"}:
            quote = ch
            j = i + 1
            while j < n:
                if sql[j] == quote:
                    if j + 1 < n and sql[j + 1] == quote:
                        j += 2
                        continue
                    break
                if sql[j] == "\\" and quote != '"':
                    j += 2
                    continue
                j += 1
            if j >= n:
                raise SqlGuardError("Unterminated SQL string or identifier literal")
            tokens.append(("LITERAL", sql[i : j + 1]))
            i = j + 1
            continue
        if ch == ";":
            tokens.append(("SEMI", ";"))
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            tokens.append(("WORD", sql[i:j]))
            i = j
            continue
        if ch.isdigit():
            j = i + 1
            while j < n and (sql[j].isdigit() or sql[j] == "."):
                j += 1
            tokens.append(("NUM", sql[i:j]))
            i = j
            continue
        tokens.append(("SYM", ch))
        i += 1
    return tokens


def guard_readonly_sql(
    sql: str,
    *,
    max_rows: int = 100,
    timeout_s: float = 10.0,
) -> GuardedQuery:
    """Validate SQL is a single read-only SELECT/WITH query and enforce LIMIT."""
    if max_rows < 1:
        raise SqlGuardError("max_rows must be >= 1")
    if timeout_s <= 0:
        raise SqlGuardError("timeout_s must be > 0")

    tokens = _tokenize_sql(sql)
    if not tokens:
        raise SqlGuardError("Empty SQL query is not allowed")

    for idx, (kind, _) in enumerate(tokens):
        if kind == "SEMI" and idx != len(tokens) - 1:
            raise SqlGuardError("Multi-statement SQL chains with ';' are blocked")

    if tokens[-1][0] == "SEMI":
        tokens = tokens[:-1]
    if not tokens:
        raise SqlGuardError("Empty SQL query is not allowed")

    first_kind, first_word = tokens[0]
    if first_kind != "WORD" or first_word.upper() not in {"SELECT", "WITH"}:
        raise SqlGuardError("Only SELECT or WITH ... SELECT queries are allowed")

    has_select = first_word.upper() == "SELECT"
    for kind, val in tokens:
        if kind != "WORD":
            continue
        upper = val.upper()
        if upper == "SELECT":
            has_select = True
        if upper in _FORBIDDEN_KEYWORDS:
            raise SqlGuardError(f"Forbidden SQL keyword detected: {upper}")

    if not has_select:
        raise SqlGuardError("CTE query must contain a SELECT statement")

    cleaned_sql = sql.strip().rstrip(";").strip()
    limit_match = _LIMIT_RE.search(cleaned_sql)
    if limit_match:
        requested = int(limit_match.group(1))
        if requested > max_rows:
            cleaned_sql = _LIMIT_RE.sub(f"LIMIT {max_rows}", cleaned_sql)
    else:
        cleaned_sql = f"{cleaned_sql} LIMIT {max_rows}"

    return GuardedQuery(sql=cleaned_sql, max_rows=max_rows, timeout_s=timeout_s)


__all__ = ["GuardedQuery", "SqlGuardError", "guard_readonly_sql"]
