"""Unit tests for SandboxQuotaEnforcer per-user and system-wide concurrency caps.

Targets: packages/sandbox/quota.py with SQLite AsyncSession and local tracking.
Invariants: Quota breach raises retryable QUOTA_CONCURRENT_LIMIT (HTTP 429).
"""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxStatus
from packages.db.models.sandbox import SandboxModel
from packages.db.models.task import TaskModel
from packages.db.models.user import UserModel
from packages.sandbox.quota import SandboxQuotaConfig, SandboxQuotaEnforcer

pytestmark = pytest.mark.unit


async def _seed_user_sandbox(
    session: AsyncSession,
    *,
    user_id: str,
    status: SandboxStatus = SandboxStatus.ready,
    with_task: bool = True,
) -> SandboxModel:
    task_id: str | None = None
    if with_task:
        task = TaskModel(
            id=new_ulid(),
            user_id=user_id,
            title="quota-task",
            prompt="run sandbox",
        )
        session.add(task)
        await session.flush()
        task_id = task.id
    sb = SandboxModel(
        id=new_ulid(),
        task_id=task_id,
        provider="fake",
        external_id=f"fake-{new_ulid()[:8]}",
        status=status.value,
    )
    session.add(sb)
    await session.flush()
    return sb


async def test_per_user_and_system_quota_enforcement_db(
    db_session: AsyncSession,
) -> None:
    """Enforcer counts active DB sandboxes per user/system and frees stopped slots."""
    u1 = UserModel(id=new_ulid(), email="u1@example.com", name="U1")
    u2 = UserModel(id=new_ulid(), email="u2@example.com", name="U2")
    u3 = UserModel(id=new_ulid(), email="u3@example.com", name="U3")
    db_session.add_all([u1, u2, u3])
    await db_session.flush()

    enforcer = SandboxQuotaEnforcer(
        config=SandboxQuotaConfig(max_per_user=2, max_system=3),
        session=db_session,
    )
    # Warm-pool row without task_id must not exhaust quota by default.
    await _seed_user_sandbox(
        db_session, user_id=u1.id, status=SandboxStatus.ready, with_task=False
    )
    s1 = await _seed_user_sandbox(db_session, user_id=u1.id, status=SandboxStatus.busy)
    await _seed_user_sandbox(db_session, user_id=u1.id, status=SandboxStatus.idle)

    with pytest.raises(AppError) as user_exc:
        await enforcer.enforce(u1.id)
    assert user_exc.value.code == ErrorCode.QUOTA_CONCURRENT_LIMIT
    assert user_exc.value.retryable is True
    assert user_exc.value.http_status == 429
    assert user_exc.value.details["scope"] == "user"

    # Stopping one sandbox frees user u1's slot.
    s1.status = SandboxStatus.stopped.value
    await db_session.flush()
    ok_u1 = await enforcer.enforce(u1.id)
    assert ok_u1.allowed is True and ok_u1.user_active == 1

    # Add two more active sandboxes so system reaches cap (3).
    await _seed_user_sandbox(db_session, user_id=u2.id, status=SandboxStatus.ready)
    await _seed_user_sandbox(db_session, user_id=u2.id, status=SandboxStatus.ready)
    with pytest.raises(AppError) as sys_exc:
        await enforcer.enforce(u3.id)
    assert sys_exc.value.code == ErrorCode.QUOTA_CONCURRENT_LIMIT
    assert sys_exc.value.retryable is True
    assert sys_exc.value.details["scope"] == "system"


async def test_local_in_memory_acquire_and_release() -> None:
    """In-memory tracker enforces concurrency cap and returns slot upon release."""
    enforcer = SandboxQuotaEnforcer(
        config=SandboxQuotaConfig(max_per_user=1, max_system=2)
    )
    await enforcer.acquire("alice", "sb-1")
    with pytest.raises(AppError) as exc:
        await enforcer.acquire("alice", "sb-2")
    assert exc.value.code == ErrorCode.QUOTA_CONCURRENT_LIMIT
    assert exc.value.retryable is True

    assert await enforcer.release("sb-1") is True
    status = await enforcer.acquire("alice", "sb-2")
    assert status.allowed is True and status.user_active == 1
