"""Unit tests for `packages.platform.feature_flags.service`."""

from __future__ import annotations

import pytest

from packages.platform.feature_flags.rules import FlagContext
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore


@pytest.mark.asyncio
async def test_flag_service_caches_and_invalidates_on_update() -> None:
    store = FeatureFlagStore()
    svc = FeatureFlagService(store, ttl_seconds=60.0)

    assert await svc.is_enabled("ext_connectors") is False
    await svc.set_flag(
        "ext_connectors", enabled=True, rules={"org_allowlist": ["org-1"]}
    )
    assert (
        await svc.is_enabled("ext_connectors", context=FlagContext(org_id="org-1"))
        is True
    )
    assert (
        await svc.is_enabled("ext_connectors", context=FlagContext(org_id="org-2"))
        is False
    )
