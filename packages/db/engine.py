"""Async SQLAlchemy engine, session factory, pool settings, and health ping.

Callers: packages/db/unit_of_work.py, API/worker startup, and tests.
Constraints: Supports asyncpg (PostgreSQL) and aiosqlite (SQLite) without eager init.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from packages.config import DatabaseSettings, get_settings

_ENGINE_CACHE: dict[str, AsyncEngine] = {}


def normalize_async_database_url(url: str) -> str:
    """Normalize PostgreSQL or SQLite URLs to their async SQLAlchemy driver schemes."""
    trimmed = url.strip()
    if trimmed.startswith("postgres://"):
        return "postgresql+asyncpg://" + trimmed.removeprefix("postgres://")
    if trimmed.startswith("postgresql://"):
        return "postgresql+asyncpg://" + trimmed.removeprefix("postgresql://")
    if trimmed.startswith("postgresql+psycopg://"):
        return "postgresql+asyncpg://" + trimmed.removeprefix("postgresql+psycopg://")
    if trimmed.startswith("sqlite://"):
        return "sqlite+aiosqlite://" + trimmed.removeprefix("sqlite://")
    return trimmed


def _install_sqlite_pragmas(engine: AsyncEngine, *, is_memory: bool) -> None:
    @event.listens_for(engine.sync_engine, "connect")
    def _configure_sqlite(dbapi_conn: Any, _conn_record: Any) -> None:
        cursor = dbapi_conn.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            if not is_memory:
                cursor.execute("PRAGMA journal_mode=WAL")
        finally:
            cursor.close()


def create_db_engine(
    database_url: str | None = None,
    *,
    db_settings: DatabaseSettings | None = None,
    echo: bool | None = None,
) -> AsyncEngine:
    """Create a dialect-configured AsyncEngine for PostgreSQL or SQLite."""
    cfg = db_settings if db_settings is not None else None
    if database_url is None:
        if cfg is None:
            cfg = get_settings().db
        raw_url = cfg.url
    else:
        raw_url = database_url

    async_url = normalize_async_database_url(raw_url)
    echo_flag = echo if echo is not None else (cfg.echo if cfg is not None else False)

    if async_url.startswith("sqlite"):
        is_memory = ":memory:" in async_url or "mode=memory" in async_url
        kwargs: dict[str, Any] = {
            "echo": echo_flag,
            "connect_args": {"check_same_thread": False, "timeout": 30},
        }
        if is_memory:
            kwargs["poolclass"] = StaticPool
        engine = create_async_engine(async_url, **kwargs)
        _install_sqlite_pragmas(engine, is_memory=is_memory)
        return engine

    pool_size = cfg.pool_size if cfg is not None else 10
    max_overflow = cfg.max_overflow if cfg is not None else 20
    pool_timeout = cfg.pool_timeout_seconds if cfg is not None else 30.0
    return create_async_engine(
        async_url,
        echo=echo_flag,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_timeout=pool_timeout,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


def create_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Build an AsyncSession factory configured with expire_on_commit=False."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


def get_engine() -> AsyncEngine:
    """Return the process-wide cached AsyncEngine built lazily from Settings."""
    cached = _ENGINE_CACHE.get("default")
    if cached is None:
        cached = create_db_engine()
        _ENGINE_CACHE["default"] = cached
    return cached


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return an AsyncSession factory bound to the default cached engine."""
    return create_session_factory(get_engine())


async def ping(engine: AsyncEngine | None = None) -> bool:
    """Execute SELECT 1 against the database engine and return health status."""
    target = engine if engine is not None else get_engine()
    try:
        async with target.connect() as conn:
            result = await conn.scalar(text("SELECT 1"))
            return bool(result == 1)
    except (SQLAlchemyError, OSError):
        return False


async def close_engine(engine: AsyncEngine | None = None) -> None:
    """Dispose the supplied engine or the cached default engine cleanly."""
    if engine is not None:
        await engine.dispose()
        return
    cached = _ENGINE_CACHE.pop("default", None)
    if cached is not None:
        await cached.dispose()


async def reset_engine() -> None:
    """Dispose and clear the cached default engine (for tests and restarts)."""
    await close_engine(None)


__all__ = [
    "close_engine",
    "create_db_engine",
    "create_session_factory",
    "get_engine",
    "get_session_factory",
    "normalize_async_database_url",
    "ping",
    "reset_engine",
]
