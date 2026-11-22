"""Server-side proxy database driver registry and secret-safe DSN builder.

Callers: SpecConnector (mode=db), server-side DB proxy runner.
Constraints: Never exposes raw DB passwords in logs, events, or repr().
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Final

from packages.connectors.spec_engine.schema import SpecDbConfig
from packages.connectors.spec_engine.sql_guard import GuardedQuery

_DSN_PASSWORD_RE: Final[re.Pattern[str]] = re.compile(
    r"([a-zA-Z0-9+._-]+://[^:/@\s]+:)([^@/\s]+)(@)"
)


@dataclass(frozen=True, slots=True)
class DbDriverSpec:
    """Metadata for a supported server-side database driver."""

    engine: str
    driver: str
    scheme: str
    default_port: int


_DRIVERS: Final[dict[str, DbDriverSpec]] = {
    "postgres": DbDriverSpec(
        engine="postgres",
        driver="asyncpg",
        scheme="postgresql+asyncpg",
        default_port=5432,
    ),
    "mysql": DbDriverSpec(
        engine="mysql",
        driver="aiomysql",
        scheme="mysql+aiomysql",
        default_port=3306,
    ),
    "sqlite": DbDriverSpec(
        engine="sqlite",
        driver="aiosqlite",
        scheme="sqlite+aiosqlite",
        default_port=0,
    ),
    "mssql": DbDriverSpec(
        engine="mssql",
        driver="aioodbc",
        scheme="mssql+aioodbc",
        default_port=1433,
    ),
}


@dataclass(frozen=True, slots=True)
class ProxyDbPayload:
    """Server-side proxy execution payload without plaintext credentials."""

    engine: str
    driver: str
    proxy_url: str
    sql: str
    max_rows: int
    timeout_s: float
    account_id: str

    def to_event_dict(self) -> dict[str, Any]:
        """Return a log/event-safe dictionary (never contains credentials)."""
        return {
            "engine": self.engine,
            "driver": self.driver,
            "proxy_url": redact_dsn(self.proxy_url),
            "max_rows": self.max_rows,
            "timeout_s": self.timeout_s,
            "account_id": self.account_id,
        }


def redact_dsn(dsn: str) -> str:
    """Mask any embedded password in a DSN or URL string."""
    return _DSN_PASSWORD_RE.sub(r"\1[REDACTED]\3", dsn)


def get_driver_spec(engine: str) -> DbDriverSpec:
    """Return DbDriverSpec for a supported engine or raise KeyError."""
    spec = _DRIVERS.get(engine.lower())
    if spec is None:
        raise KeyError(f"Unsupported database engine: {engine!r}")
    return spec


def build_proxy_payload(
    *,
    db_config: SpecDbConfig,
    query: GuardedQuery,
    account_id: str,
) -> ProxyDbPayload:
    """Build a server-side proxy payload for executing a guarded SQL query."""
    driver_spec = get_driver_spec(db_config.engine)
    proxy_url = db_config.proxy_url or "https://db-proxy.internal/v1/query"
    return ProxyDbPayload(
        engine=driver_spec.engine,
        driver=driver_spec.driver,
        proxy_url=proxy_url,
        sql=query.sql,
        max_rows=query.max_rows,
        timeout_s=query.timeout_s,
        account_id=account_id,
    )


__all__ = [
    "DbDriverSpec",
    "ProxyDbPayload",
    "build_proxy_payload",
    "get_driver_spec",
    "redact_dsn",
]
