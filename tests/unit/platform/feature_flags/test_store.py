"""Unit tests for `packages.platform.feature_flags.store`."""

from __future__ import annotations

import pytest

from packages.platform.feature_flags.store import FeatureFlagStore, FlagRecord


@pytest.mark.asyncio
async def test_flag_store_env_override_wins() -> None:
    store = FeatureFlagStore(
        initial={"ext_mcp": FlagRecord(key="ext_mcp", enabled=False)},
        environ={"FF_EXT_MCP": "true"},
    )
    rec = await store.get("ext_mcp")
    assert rec.enabled is True

    await store.set("ext_skills", enabled=True)
    assert (await store.get("ext_skills")).enabled is True
    assert len(await store.list_all()) == 2
