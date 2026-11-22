"""Unit tests for `packages.platform.status`."""

from __future__ import annotations

import pytest

from packages.platform.status import aggregate_status


@pytest.mark.asyncio
async def test_status_aggregator_reflects_dependency_outage() -> None:
    async def _ok() -> bool:
        return True

    async def _down() -> bool:
        return False

    healthy = await aggregate_status({"db": _ok, "redis": _ok})
    assert healthy.overall == "operational"

    degraded = await aggregate_status({"db": _ok, "redis": _down})
    assert degraded.overall == "degraded"
    assert any(
        d.name == "redis" and d.status == "outage" for d in degraded.dependencies
    )
