"""Unit tests for `packages.connectors.oauth.token_refresh`."""

from __future__ import annotations

import asyncio

import pytest

from packages.connectors.errors import TokenExpiredError
from packages.connectors.oauth.token_refresh import TokenRefresher


@pytest.mark.asyncio
async def test_token_refresher_single_flight_and_failure_marks_expired() -> None:
    calls = 0

    async def _refresh(account_id: str) -> dict[str, str]:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return {"access_token": "fresh", "account_id": account_id}

    refresher = TokenRefresher(refresh_fn=_refresh)
    results = await asyncio.gather(
        *[refresher.refresh("acc-1", "gmail") for _ in range(10)]
    )
    assert calls == 1
    assert all(r["access_token"] == "fresh" for r in results)

    expired_ids: list[str] = []

    async def _fail_refresh(account_id: str) -> dict[str, str]:
        raise RuntimeError("invalid_grant")

    async def _mark_expired(account_id: str) -> None:
        expired_ids.append(account_id)

    failing = TokenRefresher(refresh_fn=_fail_refresh, mark_expired_fn=_mark_expired)
    with pytest.raises(TokenExpiredError):
        await failing.refresh("acc-2", "gmail")
    assert expired_ids == ["acc-2"]
