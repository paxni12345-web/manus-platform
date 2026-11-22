"""Unit tests for spec_engine.sql_guard read-only SQL enforcement."""

from __future__ import annotations

import pytest

from packages.connectors.spec_engine.sql_guard import (
    SqlGuardError,
    guard_readonly_sql,
)


def test_allows_select_and_with_cte_and_enforces_limit() -> None:
    q1 = guard_readonly_sql("SELECT id, name FROM users", max_rows=50, timeout_s=5.0)
    assert q1.sql == "SELECT id, name FROM users LIMIT 50"
    assert q1.max_rows == 50
    assert q1.timeout_s == 5.0

    q2 = guard_readonly_sql(
        "WITH cte AS (SELECT id FROM orders) SELECT * FROM cte LIMIT 500",
        max_rows=100,
    )
    assert q2.sql.endswith("LIMIT 100")


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE users",
        "INSERT INTO users VALUES (1, 'a')",
        "UPDATE users SET name = 'x'",
        "DELETE FROM users WHERE id = 1",
        "ALTER TABLE users ADD COLUMN x INT",
        "TRUNCATE TABLE users",
        "GRANT ALL ON users TO public",
        "SELECT 1; DROP TABLE users",
        "SELECT 1; SELECT 2",
        "WITH d AS (DELETE FROM users RETURNING *) SELECT * FROM d",
    ],
)
def test_blocks_ddl_dml_and_multistatement_chains(bad_sql: str) -> None:
    with pytest.raises(SqlGuardError):
        guard_readonly_sql(bad_sql)
