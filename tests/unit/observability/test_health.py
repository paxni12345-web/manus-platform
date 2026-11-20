"""Unit tests for ReadinessCheckRegistry health/readiness probing."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest

from packages.observability.health import (
    ReadinessCheckRegistry,
    ReadinessRegistry,
)
from packages.observability.logging import REDACTED_MASK, register_secret_values


def test_registry_registration_validation_and_alias() -> None:
    assert ReadinessRegistry is ReadinessCheckRegistry
    reg = ReadinessCheckRegistry()
    assert reg.list_checks() == []

    with pytest.raises(ValueError):
        reg.register("   ", lambda: True)
    with pytest.raises(ValueError):
        reg.register("db", lambda: True, timeout_s=0)

    reg.register(" db ", lambda: True)
    reg.register("cache", lambda: True, critical=False)
    assert reg.list_checks() == ["db", "cache"]
    reg.unregister("cache")
    assert reg.list_checks() == ["db"]


@pytest.mark.asyncio
async def test_empty_and_all_healthy_checks() -> None:
    reg = ReadinessCheckRegistry()
    empty = await reg.check_all()
    assert empty.status == "ready"
    assert empty.ready is True
    assert empty.checks == {}
    assert empty.total_latency_ms == 0.0

    async def async_db() -> dict[str, Any]:
        return {"ok": True, "pool_free": 4}

    reg.register("db", async_db, critical=True)
    reg.register("sync_flag", lambda: True, critical=False)

    report = await reg.check_all()
    assert report.status == "ready"
    assert report.ready is True
    payload = report.to_dict()
    assert payload["checks"]["db"]["details"] == {"ok": True, "pool_free": 4}
    assert payload["checks"]["sync_flag"]["status"] == "ok"
    assert payload["checks"]["sync_flag"]["latency_ms"] >= 0.0


@pytest.mark.asyncio
async def test_degraded_vs_unavailable_and_false_mapping() -> None:
    reg = ReadinessCheckRegistry()
    reg.register("db", lambda: True, critical=True)
    reg.register(
        "search",
        lambda: {"healthy": False, "error": "searxng down"},
        critical=False,
    )

    degraded = await reg.check_all(parallel=False)
    assert degraded.status == "degraded"
    assert degraded.ready is True
    assert degraded.checks["search"].error == "searxng down"

    reg.register("redis", lambda: False, critical=True)
    unavailable = await reg.check_all()
    assert unavailable.status == "unavailable"
    assert unavailable.ready is False
    assert unavailable.checks["redis"].error == "check returned False"


@pytest.mark.asyncio
async def test_timeout_and_exception_secret_scrubbing() -> None:
    register_secret_values(["super-secret-redis-pw"])
    reg = ReadinessCheckRegistry(default_timeout_s=0.05)

    async def slow() -> bool:
        await asyncio.sleep(0.5)
        return True

    def failing() -> bool:
        raise RuntimeError(
            "failed postgres://u:super-secret-redis-pw@host/db sk-proj-abcdefgh12345678"
        )

    reg.register("slow", slow, critical=True)
    reg.register("broken", failing, critical=False)

    report = await reg.check_all()
    assert report.status == "unavailable"
    assert report.ready is False
    assert "timed out" in (report.checks["slow"].error or "")
    err = report.checks["broken"].error or ""
    assert "super-secret-redis-pw" not in err
    assert "sk-proj-" not in err
    assert REDACTED_MASK in err


@pytest.mark.asyncio
async def test_parallel_execution_runs_concurrently() -> None:
    reg = ReadinessCheckRegistry(default_timeout_s=1.0)

    async def delay() -> bool:
        await asyncio.sleep(0.06)
        return True

    for name in ("a", "b", "c", "d"):
        reg.register(name, delay)

    started = time.perf_counter()
    report = await reg.check_all(parallel=True)
    elapsed = time.perf_counter() - started
    assert report.ready is True
    assert elapsed < 0.2
