"""Unit tests for `apps.worker.webhook_dispatch_worker`."""

from __future__ import annotations

import httpx
import pytest
import respx

from apps.worker.webhook_dispatch_worker import WebhookDispatchWorker
from packages.contracts.common import new_ulid
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.webhook_repo import WebhookRepository
from packages.platform.webhooks_out.dispatcher import WebhookDispatcher


@pytest.mark.asyncio
@respx.mock
async def test_webhook_dispatch_worker_delivers_and_schedules_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "packages.security.ssrf_guard.default_dns_resolver",
        lambda host, port: ("93.184.216.34",),
    )
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    dispatcher = WebhookDispatcher()

    try:
        async with factory() as session:
            repo = WebhookRepository(session)
            ep = await repo.create_endpoint(
                owner_type="user",
                owner_id=new_ulid(),
                url="https://hooks.example.com/cb",
                secret_hash="h" * 64,
                events=["task.done"],
            )
            await repo.enqueue_delivery(endpoint_id=ep.id, event_id=new_ulid())
            await session.commit()

        respx.post("https://hooks.example.com/cb").mock(
            return_value=httpx.Response(500)
        )
        worker = WebhookDispatchWorker(dispatcher)
        async with factory() as session:
            summary = await worker.process_due(
                session=session,
                secrets_by_endpoint={ep.id: "whsec_live"},
            )
            await session.commit()
        assert summary == {"delivered": 0, "failed": 1, "dead_letter": 0}
    finally:
        await dispatcher.aclose()
        await close_engine(engine)
