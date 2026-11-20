"""Unit tests for apps.worker.reaper_job sandbox, approval, and ask_user expiry."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.worker.reaper_job import ReaperJob
from packages.config.settings import DatabaseSettings, Settings
from packages.contracts.sandbox import SandboxSpec
from packages.db.base import Base
from packages.db.models import (
    ApprovalModel,
    EventModel,
    SandboxModel,
    TaskModel,
    UserModel,
)
from packages.db.unit_of_work import UnitOfWork
from packages.sandbox.providers import FakeProvider
from packages.sandbox.reaper import SandboxReaper


async def test_reaper_job_cleans_sandboxes_approvals_and_stale_ask_user(
    tmp_path: Path,
) -> None:
    """ReaperJob destroys expired sandboxes, expires approvals, cancels stale ask."""
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'reaper.db'}"
    engine = create_async_engine(db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)

    def uow_fn() -> UnitOfWork:
        return UnitOfWork(session_factory=sf)

    now = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
    cfg = Settings(app_env="test", db=DatabaseSettings(url=db_url))
    provider = FakeProvider(cfg)
    try:
        sbx_info = await provider.create(
            "tsk_sbx", SandboxSpec(image="manus-sandbox:test")
        )
        sbx_id = str(sbx_info.id)
        async with uow_fn() as uow:
            uow.session.add(
                UserModel(id="usr_rp1", email="rp@example.com", name="Reaper")
            )
            uow.session.add(
                TaskModel(
                    id="tsk_sbx",
                    user_id="usr_rp1",
                    title="Sbx",
                    prompt="p",
                    status="running",
                )
            )
            uow.session.add(
                TaskModel(
                    id="tsk_old_ask",
                    user_id="usr_rp1",
                    title="Old ask",
                    prompt="p",
                    status="waiting_user",
                    last_heartbeat_at=now - timedelta(hours=25),
                )
            )
            uow.session.add(
                TaskModel(
                    id="tsk_new_ask",
                    user_id="usr_rp1",
                    title="New ask",
                    prompt="p",
                    status="waiting_user",
                    last_heartbeat_at=now - timedelta(hours=2),
                )
            )
            uow.session.add(
                EventModel(
                    id="evt_ask_old",
                    task_id="tsk_old_ask",
                    seq=1,
                    type="ask_user",
                    payload={"question": "continue?"},
                    created_at=now - timedelta(hours=25),
                )
            )
            uow.session.add(
                EventModel(
                    id="evt_ask_new",
                    task_id="tsk_new_ask",
                    seq=1,
                    type="ask_user",
                    payload={"question": "confirm?"},
                    created_at=now - timedelta(hours=1),
                )
            )
            uow.session.add(
                SandboxModel(
                    id=sbx_id,
                    task_id="tsk_sbx",
                    provider="fake",
                    external_id=sbx_info.external_id,
                    status="ready",
                    last_activity_at=now - timedelta(hours=2),
                    expires_at=now - timedelta(minutes=5),
                )
            )
            uow.session.add(
                ApprovalModel(
                    id="apr_due_1",
                    task_id="tsk_sbx",
                    action="deploy_site",
                    status="pending",
                    expires_at=now - timedelta(minutes=1),
                )
            )

        sbx_reaper = SandboxReaper(provider=provider, settings=cfg, uow_factory=uow_fn)
        job = ReaperJob(
            uow_factory=uow_fn,
            sandbox_reaper=sbx_reaper,
            interval_seconds=1.0,
            ask_user_timeout_seconds=86_400,
            clock=lambda: now,
        )
        report = await job.run_once(now=now)
        assert report.errors == []
        assert report.expired_approvals == 1
        assert report.cancelled_ask_user_task_ids == ["tsk_old_ask"]
        assert len(report.sandbox_report.hard_deleted) == 1

        async with uow_fn() as uow:
            apr = await uow.session.get(ApprovalModel, "apr_due_1")
            old_t = await uow.tasks.get("tsk_old_ask")
            new_t = await uow.tasks.get("tsk_new_ask")
            sbx = await uow.session.get(SandboxModel, sbx_id)
            assert apr is not None and apr.status == "expired"
            assert old_t is not None and old_t.status == "cancelled"
            assert new_t is not None and new_t.status == "waiting_user"
            assert sbx is not None and sbx.status == "deleted"
    finally:
        await engine.dispose()
