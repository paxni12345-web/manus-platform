"""Unit tests for Alembic migration `0011_memory_pgvector`.

Callers: Pytest E0 migration test suite.
Constraints: Verifies SQLite upgrade/insert/query and PG vector/HNSW/GIN DDL.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command, op
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

from packages.db.engine import close_engine, create_db_engine


def _alembic_config(url: str) -> Config:
    repo_root = Path(__file__).resolve().parents[5]
    cfg = Config(str(repo_root / "packages" / "db" / "migrations" / "alembic.ini"))
    cfg.set_main_option(
        "script_location",
        str(repo_root / "packages" / "db" / "migrations"),
    )
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.mark.asyncio
async def test_0011_memory_tables_and_vector_insert_query(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path / 'm0011.db'}"
    engine = create_db_engine(url)
    cfg = _alembic_config(url)

    def _upgrade_and_inspect(sync_conn: Connection) -> set[str]:
        cfg.attributes["connection"] = sync_conn
        command.upgrade(cfg, "0011")
        return set(inspect(sync_conn).get_table_names())

    try:
        async with engine.begin() as conn:
            tables = await conn.run_sync(_upgrade_and_inspect)
            assert {"memory_items", "documents", "memory_chunks"}.issubset(tables)

            await conn.execute(
                text(
                    "INSERT INTO memory_items "
                    "(id, scope, owner_id, kind, text) VALUES "
                    "('01JMEM00000000000000000001', 'user', "
                    "'usr_1', 'fact', 'Prefers dark mode')"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO memory_chunks "
                    "(id, item_id, owner_id, ordinal, text, embedding, tsv) VALUES "
                    "('01JCHK00000000000000000001', "
                    "'01JMEM00000000000000000001', "
                    "'usr_1', 0, 'Prefers dark mode', "
                    "'[0.1, 0.2]', 'prefer dark mode')"
                )
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT id, owner_id, text FROM memory_chunks "
                        "WHERE item_id = '01JMEM00000000000000000001'"
                    )
                )
            ).fetchone()
            assert row is not None
            assert row[1] == "usr_1"
    finally:
        await close_engine(engine)


def test_0011_emits_pgvector_extension_and_hnsw_gin_on_postgres(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    migration = importlib.import_module(
        "packages.db.migrations.versions.0011_memory_pgvector"
    )
    executed: list[str] = []
    created_tables: list[str] = []

    monkeypatch.setattr(
        op,
        "get_bind",
        lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )
    monkeypatch.setattr(op, "execute", lambda sql: executed.append(str(sql)))
    monkeypatch.setattr(
        op, "create_table", lambda name, *a, **kw: created_tables.append(name)
    )
    monkeypatch.setattr(op, "create_index", lambda *a, **kw: None)
    monkeypatch.setattr(op, "drop_index", lambda *a, **kw: None)
    monkeypatch.setattr(op, "drop_table", lambda *a, **kw: None)

    migration.upgrade()
    joined_up = "\n".join(executed)
    assert "CREATE EXTENSION IF NOT EXISTS vector" in joined_up
    assert "USING hnsw (embedding vector_cosine_ops)" in joined_up
    assert "USING gin (tsv)" in joined_up
    assert created_tables == ["memory_items", "documents", "memory_chunks"]

    executed.clear()
    migration.downgrade()
    joined_down = "\n".join(executed)
    assert "DROP INDEX IF EXISTS ix_memory_chunks_tsv_gin" in joined_down
    assert "DROP INDEX IF EXISTS ix_memory_chunks_embedding_hnsw" in joined_down
