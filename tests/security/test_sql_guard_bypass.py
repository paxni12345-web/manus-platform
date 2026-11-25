"""Security tests for read-only SQL guard bypass attempts.

Target: packages.connectors.spec_engine.sql_guard.guard_readonly_sql.
Constraints: Pure offline; <= 100 LOC.
"""

from __future__ import annotations

import pytest

from packages.connectors.spec_engine.sql_guard import SqlGuardError, guard_readonly_sql


@pytest.mark.parametrize(
    "malicious_sql",
    [
        "DROP TABLE users",
        "DR/*bypass*/OP TABLE users",
        "SELECT 1; DROP TABLE users",
        "SELECT 1; -- comment\nDELETE FROM users",
        "WITH cte AS (DELETE FROM users RETURNING *) SELECT * FROM cte",
        "WITH cte AS (INSERT INTO logs VALUES (1) RETURNING *) SELECT * FROM cte",
        "SELECT * INTO OUTFILE '/tmp/pwn.csv' FROM users",
        "UPDATE users SET role='admin' WHERE id=1",
        "PRAGMA table_info(users)",
        "ATTACH DATABASE '/tmp/x.db' AS x",
        "\uff33\uff25\uff2c\uff25\uff23\uff34 1",
    ],
)
def test_sql_guard_blocks_bypass_attempts(malicious_sql: str) -> None:
    """Comments, multi-statement chains, writable CTEs, and DDL/DML are blocked."""
    with pytest.raises(SqlGuardError):
        guard_readonly_sql(malicious_sql)


def test_sql_guard_enforces_limit_on_valid_select() -> None:
    """Valid SELECT without LIMIT gets LIMIT injected; existing high LIMIT is capped."""
    q1 = guard_readonly_sql("SELECT id, name FROM customers", max_rows=50)
    assert "LIMIT 50" in q1.sql.upper()

    q2 = guard_readonly_sql("SELECT id FROM customers LIMIT 99999", max_rows=50)
    assert q2.max_rows == 50
    assert "LIMIT 50" in q2.sql.upper()
