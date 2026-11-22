"""Offline unit tests for LocalServerHealthChecker using respx."""

from __future__ import annotations

import httpx
import respx

from packages.llm.local.health import (
    LocalBackend,
    LocalEndpoint,
    LocalServerHealthChecker,
)


@respx.mock
async def test_local_health_down_falls_back_to_healthy_endpoint() -> None:
    respx.get("http://localhost:11434/api/tags").mock(return_value=httpx.Response(503))
    respx.get("http://localhost:8000/health").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )

    primary = LocalEndpoint(
        "ollama-local", "http://localhost:11434", LocalBackend.ollama
    )
    backup = LocalEndpoint("vllm-local", "http://localhost:8000", LocalBackend.vllm)

    checker = LocalServerHealthChecker()
    selected, statuses = await checker.select_healthy(primary, [backup])
    assert selected == backup
    assert len(statuses) == 2
    assert statuses[0].healthy is False
    assert statuses[1].healthy is True
