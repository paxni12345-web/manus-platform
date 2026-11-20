"""Unit tests for `packages.db.engine`.

Callers: Pytest B03 unit test suite.
Constraints: Uses in-memory/tmp_path SQLite async engines; zero live Postgres calls.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.db.engine import (
    close_engine,
    create_db_engine,
    create_session_factory,
    normalize_async_database_url,
    ping,
)


def test_normalize_async_database_url_rewrites_pg_and_sqlite() -> None:
    assert (
        normalize_async_database_url("postgres://u:p@host/db")
        == "postgresql+asyncpg://u:p@host/db"
    )
    assert (
        normalize_async_database_url("postgresql://u:p@host/db")
        == "postgresql+asyncpg://u:p@host/db"
    )
    assert (
        normalize_async_database_url("postgresql+psycopg://u:p@host/db")
        == "postgresql+asyncpg://u:p@host/db"
    )
    assert normalize_async_database_url("sqlite:///tmp/test.db") == (
        "sqlite+aiosqlite:///tmp/test.db"
    )


@pytest.mark.asyncio
async def test_ping_succeeds_on_sqlite_and_fails_on_bad_url(tmp_path: Path) -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    try:
        assert await ping(engine) is True
        factory = create_session_factory(engine)
        assert factory is not None
    finally:
        await close_engine(engine)

    missing_parent = tmp_path / "nonexistent_dir" / "missing.db"
    bad_engine = create_db_engine(f"sqlite+aiosqlite:///{missing_parent}")
    try:
        assert await ping(bad_engine) is False
    finally:
        await close_engine(bad_engine)
