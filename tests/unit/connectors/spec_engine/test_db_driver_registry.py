"""Unit tests for spec_engine.db_driver_registry."""

from __future__ import annotations

from packages.connectors.spec_engine.db_driver_registry import (
    build_proxy_payload,
    get_driver_spec,
    redact_dsn,
)
from packages.connectors.spec_engine.schema import SpecDbConfig
from packages.connectors.spec_engine.sql_guard import guard_readonly_sql


def test_password_never_appears_in_event_or_redacted_dsn() -> None:
    secret_dsn = "postgresql://admin:Sup3rS3cretPass@db.internal:5432/prod"
    masked = redact_dsn(secret_dsn)
    assert "Sup3rS3cretPass" not in masked
    assert "[REDACTED]" in masked

    cfg = SpecDbConfig(engine="postgres", proxy_url=secret_dsn, max_rows=50)
    query = guard_readonly_sql("SELECT 1", max_rows=50)
    payload = build_proxy_payload(db_config=cfg, query=query, account_id="acc-1")
    event = payload.to_event_dict()
    assert "Sup3rS3cretPass" not in str(event)
    assert get_driver_spec("postgres").driver == "asyncpg"
