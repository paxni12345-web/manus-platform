"""Async Alembic migration environment configured from Settings or alembic.ini.

Callers: Alembic CLI ('alembic -c packages/db/migrations/alembic.ini upgrade head').
Constraints: Supports async PostgreSQL and SQLite with compare_type enabled.
"""

from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from packages.config import get_settings
from packages.db.engine import normalize_async_database_url
from packages.db.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def resolve_database_url() -> str:
    """Resolve the async database URL from Alembic config, env, or Settings."""
    configured = (config.get_main_option("sqlalchemy.url") or "").strip()
    if configured:
        return normalize_async_database_url(configured)
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return normalize_async_database_url(env_url)
    return normalize_async_database_url(get_settings().db.url)


def _configure_context(
    connection: Connection | None,
    *,
    url: str | None = None,
) -> None:
    dialect_name = connection.dialect.name if connection is not None else ""
    is_sqlite = dialect_name == "sqlite" or (
        url is not None and url.startswith("sqlite")
    )
    context.configure(
        connection=connection,
        url=url,
        target_metadata=target_metadata,
        literal_binds=connection is None,
        compare_type=True,
        compare_server_default=True,
        render_as_batch=is_sqlite,
        dialect_opts={"paramstyle": "named"} if connection is None else {},
    )


def run_migrations_offline() -> None:
    """Run Alembic migrations in offline SQL generation mode."""
    url = resolve_database_url()
    _configure_context(None, url=url)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Execute migrations synchronously inside an async connection.run_sync call."""
    _configure_context(connection)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations over an active connection."""
    url = resolve_database_url()
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = url
    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    """Run Alembic migrations in online mode, reusing supplied connections."""
    prebound = config.attributes.get("connection")
    if isinstance(prebound, Connection):
        do_run_migrations(prebound)
        return
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
