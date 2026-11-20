"""Unit tests for WarmPoolManager bounds, atomic claims, and replenishment.

Targets: packages/sandbox/pool.py with FakeProvider and SQLite SandboxRepository.
Invariants: Concurrent claims never return duplicate sandboxes; pool stays bounded.
"""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from packages.config import Settings
from packages.config.limits import SANDBOX_WARM_POOL_MAX, SANDBOX_WARM_POOL_MIN
from packages.contracts.sandbox import SandboxSpec, SandboxStatus
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.sandbox.pool import WarmPoolConfig, WarmPoolManager
from packages.sandbox.providers.fake import FakeProvider

pytestmark = pytest.mark.unit


async def test_ensure_warm_respects_min_and_max_bounds(
    test_settings: Settings, db_session: AsyncSession
) -> None:
    """WarmPoolManager pre-warms to min_size (2) and caps at max_size (5)."""
    provider = FakeProvider(settings=test_settings)
    repo = SandboxRepository(db_session)
    pool = WarmPoolManager(
        provider=provider,
        settings=test_settings,
        lease_store=repo,
        spec=SandboxSpec(image="manus-sandbox:test"),
        auto_replenish=False,
    )
    try:
        added_default = await pool.ensure_warm()
        assert len(added_default) == SANDBOX_WARM_POOL_MIN == 2
        assert await pool.warm_count() == 2

        added_capped = await pool.ensure_warm(target=10)
        assert len(added_capped) == SANDBOX_WARM_POOL_MAX - SANDBOX_WARM_POOL_MIN
        assert await pool.warm_count() == SANDBOX_WARM_POOL_MAX == 5
        assert len(await provider.list()) == 5
    finally:
        await pool.aclose()
        provider.cleanup_all()


async def test_concurrent_claim_is_atomic_and_replenishes(
    test_settings: Settings, db_session: AsyncSession
) -> None:
    """Concurrent claims never get duplicates and trigger replenishment back to min."""
    provider = FakeProvider(settings=test_settings)
    repo = SandboxRepository(db_session)
    pool = WarmPoolManager(
        provider=provider,
        settings=test_settings,
        config=WarmPoolConfig(min_size=3, max_size=5),
        lease_store=repo,
        spec=SandboxSpec(image="manus-sandbox:test"),
        auto_replenish=True,
    )
    try:
        await pool.ensure_warm()
        assert await pool.warm_count() == 3

        results = await asyncio.gather(*(pool.claim(f"task-{idx}") for idx in range(5)))
        claimed = [item for item in results if item is not None]
        empty = [item for item in results if item is None]

        assert len(claimed) == 3
        assert len(empty) == 2
        assert len({str(item.id) for item in claimed}) == 3
        assert all(item.status == SandboxStatus.busy for item in claimed)

        await pool.wait_replenish()
        assert await pool.warm_count() == 3
    finally:
        await pool.aclose()
        provider.cleanup_all()


async def test_in_memory_claim_replenish_and_drain(test_settings: Settings) -> None:
    """In-memory mode claims atomically without duplicates, replenishes, and drains."""
    provider = FakeProvider(settings=test_settings)
    pool = WarmPoolManager(
        provider=provider,
        settings=test_settings,
        config=WarmPoolConfig(min_size=2, max_size=4, replenish_interval_s=0.05),
        auto_replenish=False,
    )
    try:
        await pool.ensure_warm()
        first, second, third = await asyncio.gather(
            pool.claim("t1"), pool.claim("t2"), pool.claim("t3")
        )
        got = [item for item in (first, second, third) if item is not None]
        assert len(got) == 2
        assert len({str(item.id) for item in got}) == 2

        pool.start_background()
        await asyncio.sleep(0.08)
        assert await pool.warm_count() == 2

        drained = await pool.drain()
        assert drained == 2
        assert await pool.warm_count() == 0
    finally:
        await pool.aclose()
        provider.cleanup_all()
