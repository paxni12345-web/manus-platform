"""Chaos tests for abrupt mid-task sandbox loss, reaper cleanup, and workspace restore.

Callers: Pytest chaos suite (`pytest -m chaos tests/chaos`).
Constraints: Uses FakeProvider + SQLite + InMemorySnapshotStore (zero Docker needed).
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from packages.config.settings import Settings
from packages.contracts.common import utc_now
from packages.contracts.sandbox import ExecRequest, SandboxInfo, SandboxSpec
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository
from packages.db.unit_of_work import UnitOfWork
from packages.sandbox.manager import SandboxManager
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.providers.fake import FakeProvider
from packages.sandbox.reaper import SandboxReaper
from packages.sandbox.snapshot import InMemorySnapshotStore, WorkspaceSnapshotManager


def _uow_factory(factory: Any) -> Any:
    return lambda: UnitOfWork(session_factory=factory, autocommit=True)


class _FlakyStopProvider(FakeProvider):
    """FakeProvider failing stop() to verify reaper fault isolation."""

    async def stop(self, sandbox_id: str) -> SandboxInfo:
        raise SandboxProviderError(f"daemon unreachable stopping {sandbox_id}")


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_kill_sandbox_recovers_with_reprovision_and_snapshot_restore(
    tmp_path: Path,
    test_settings: Settings,
) -> None:
    db_path = tmp_path / "kill_sandbox.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    provider = FakeProvider(settings=test_settings)
    snap_store = InMemorySnapshotStore()
    uow_factory = _uow_factory(factory)

    try:
        async with UnitOfWork(factory) as uow:
            user = await UserRepository(uow.session).upsert_from_oauth(
                provider="google",
                subject="chaos-sb",
                email="chaos-sb@example.com",
                name="Sandbox User",
            )
            task = await TaskRepository(uow.session).create(
                user_id=user.id,
                title="Build report",
                prompt="Write report",
            )
            task_id = task.id

        manager = SandboxManager(
            provider=provider, settings=test_settings, uow_factory=uow_factory
        )
        snap_mgr = WorkspaceSnapshotManager(store=snap_store, uow_factory=uow_factory)

        first = await manager.get_or_create(
            task_id, spec=SandboxSpec(image="manus-sandbox:latest")
        )
        first_inst = provider._require(str(first.id))
        (first_inst.workdir / "deliverable.txt").write_text("v1", encoding="utf-8")
        snap = await snap_mgr.snapshot_directory(
            str(first.id), first_inst.workdir, task_id=task_id
        )

        # Simulate out-of-band container death (OOM kill / docker rm -f).
        await provider.delete(str(first.id))
        with pytest.raises(SandboxProviderError):
            await provider.exec_raw(str(first.id), ExecRequest(command="echo hi"))

        # Reaper cleans up orphaned DB lease even when container is already gone,
        # and a fresh SandboxManager provisions a replacement + restores snapshot.
        reaper = SandboxReaper(
            provider=provider,
            settings=test_settings,
            uow_factory=uow_factory,
            idle_ttl_seconds=60,
            hard_ttl_seconds=120,
            clock=lambda: utc_now() + timedelta(minutes=10),
        )
        reap_report = await reaper.run_once()
        assert str(first.id) in reap_report.hard_deleted

        recovered_mgr = SandboxManager(
            provider=provider, settings=test_settings, uow_factory=uow_factory
        )
        recreated = await recovered_mgr.get_or_create(
            task_id, spec=SandboxSpec(image="manus-sandbox:latest")
        )
        assert str(recreated.id) != str(first.id)

        recreated_inst = provider._require(str(recreated.id))
        manifest = await snap_mgr.restore_directory(
            snap.snapshot_key, recreated_inst.workdir
        )
        assert manifest.file_count >= 1
        assert (recreated_inst.workdir / "deliverable.txt").read_text(
            encoding="utf-8"
        ) == "v1"

        res = await recovered_mgr.exec(
            task_id, ExecRequest(command="cat deliverable.txt")
        )
        assert res.exit_code == 0
        assert "v1" in res.stdout
    finally:
        await close_engine(engine)


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_reaper_records_provider_errors_without_crashing_sweep(
    tmp_path: Path,
    test_settings: Settings,
) -> None:
    db_path = tmp_path / "reaper_chaos.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    provider = _FlakyStopProvider(settings=test_settings)
    uow_factory = _uow_factory(factory)

    try:
        async with UnitOfWork(factory) as uow:
            user = await UserRepository(uow.session).upsert_from_oauth(
                provider="google",
                subject="reaper-sb",
                email="reaper-sb@example.com",
                name="Reaper User",
            )
            task = await TaskRepository(uow.session).create(
                user_id=user.id,
                title="Idle task",
                prompt="Sleep",
            )
            task_id = task.id

        manager = SandboxManager(
            provider=provider, settings=test_settings, uow_factory=uow_factory
        )
        info = await manager.get_or_create(task_id)
        future_clock = utc_now() + timedelta(minutes=15)
        reaper = SandboxReaper(
            provider=provider,
            settings=test_settings,
            uow_factory=uow_factory,
            idle_ttl_seconds=60,
            hard_ttl_seconds=3600,
            clock=lambda: future_clock,
        )
        report = await reaper.run_once()
        assert len(report.errors) == 1
        assert str(info.id) in report.errors[0]
    finally:
        await close_engine(engine)
