"""Unit tests for BillingService: HMAC verification and idempotent plan transitions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import fakeredis.aioredis
import pytest

from apps.api.services.billing_service import (
    BillingService,
    compute_webhook_signature,
    verify_webhook_signature,
)
from packages.contracts.api import BillingWebhookEvent
from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode


@dataclass
class FakeBillingUser:
    id: str
    plan_id: str = "free"


class FakeBillingUoW:
    def __init__(self, user: FakeBillingUser) -> None:
        self.user = user
        self.users = self
        self.audit = self
        self.audit_events: list[dict[str, Any]] = []

    async def get(self, user_id: str) -> FakeBillingUser | None:
        return self.user if user_id == self.user.id else None

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        _ = (actor, action, target, ip)
        self.audit_events.append(dict(meta))


@pytest.mark.asyncio
async def test_idempotent_webhook_upgrade_and_cancellation() -> None:
    redis = fakeredis.aioredis.FakeRedis()
    user = FakeBillingUser(id="usr_01", plan_id="free")
    uow = FakeBillingUoW(user)
    svc = BillingService(redis_client=redis)

    upgrade_evt = BillingWebhookEvent(
        event_id="evt_up_1",
        user_id=UserId("usr_01"),
        plan_id="team",
        status="active",
    )
    res1 = await svc.process_webhook_event(uow, upgrade_evt, ip="203.0.113.5")
    assert res1.deduplicated is False
    assert res1.previous_plan == "free"
    assert res1.effective_plan == "team"
    assert user.plan_id == "team"
    assert len(uow.audit_events) == 1

    # Replaying evt_up_1 is a no-op even if user plan changed later.
    res_dup = await svc.process_webhook_event(uow, upgrade_evt, ip="203.0.113.5")
    assert res_dup.deduplicated is True
    assert len(uow.audit_events) == 1

    # Cancellation event downgrades user back to 'free'.
    cancel_evt = BillingWebhookEvent(
        event_id="evt_cancel_2",
        user_id=UserId("usr_01"),
        plan_id="team",
        status="cancelled",
    )
    res2 = await svc.process_webhook_event(uow, cancel_evt)
    assert res2.deduplicated is False
    assert res2.previous_plan == "team"
    assert res2.effective_plan == "free"
    assert user.plan_id == "free"
    assert len(uow.audit_events) == 2
    await redis.aclose()


def test_timestamped_and_raw_webhook_signatures() -> None:
    body = b'{"event_id":"evt_1","user_id":"usr_1","plan_id":"pro","status":"active"}'
    secret = "whsec-test-secret"
    ts = 1_700_000_000

    ts_sig = compute_webhook_signature(body, secret, timestamp=ts)
    verify_webhook_signature(body, ts_sig, secret, now=ts + 60)

    # Expired timestamp (> 300s skew) raises 401 AUTH_UNAUTHORIZED.
    with pytest.raises(AppError) as exp_err:
        verify_webhook_signature(body, ts_sig, secret, now=ts + 600)
    assert exp_err.value.code == ErrorCode.AUTH_UNAUTHORIZED
