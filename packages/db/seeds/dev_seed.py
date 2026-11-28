"""Idempotent development seed creating plans, dev user, API key, and sample task.

Callers: Makefile 'seed' target and local onboarding scripts.
Constraints: Strictly idempotent when run repeatedly; safe for DEV_SINGLE_USER_BYPASS.
"""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from packages.contracts.events.base import EventType
from packages.contracts.message import Role
from packages.contracts.task import TaskMode, TaskStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import TaskModel, UserModel
from packages.db.seeds.plans_seed import seed_plans
from packages.db.unit_of_work import UnitOfWork

DEV_USER_ID: Final[str] = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
DEV_USER_EMAIL: Final[str] = "dev@manus.example"
DEV_SAMPLE_TASK_ID: Final[str] = "01ARZ3NDEKTSV4RRFFQ69G5FBW"
DEV_API_KEY_PREFIX: Final[str] = "dev_local"


@dataclass(frozen=True, slots=True)
class DevSeedResult:
    """Summary of entities ensured by seed_dev."""

    user_id: str
    task_id: str
    events_seeded: int


async def seed_dev(uow: UnitOfWork) -> DevSeedResult:
    """Ensure default plans, dev user, hashed local key, and sample UI task exist."""
    await seed_plans(uow)

    user = await uow.users.get_by_email(DEV_USER_EMAIL)
    if user is None:
        user = UserModel(
            id=DEV_USER_ID,
            email=DEV_USER_EMAIL,
            name="Local Developer",
            plan_id="pro",
            locale="th",
            role="admin",
        )
        await uow.users.add(user)

    existing_key = await uow.api_keys.find_by_prefix(
        DEV_API_KEY_PREFIX, include_revoked=True
    )
    if existing_key is None:
        digest = hashlib.sha256(
            f"dev-bypass-verification-digest:{user.id}".encode()
        ).hexdigest()
        await uow.api_keys.create(
            user_id=user.id,
            prefix=DEV_API_KEY_PREFIX,
            key_hash=digest,
            name="Local Dev Key",
            scopes=("tasks:read", "tasks:write"),
        )

    task = await uow.tasks.get(DEV_SAMPLE_TASK_ID)
    if task is None:
        task = TaskModel(
            id=DEV_SAMPLE_TASK_ID,
            user_id=user.id,
            title="สรุปรายงานยอดขายตัวอย่าง (Sample Task)",
            prompt="วิเคราะห์ไฟล์ตัวอย่างและสร้างสรุปรายงานภาษาไทย",
            mode=TaskMode.fast.value,
            status=TaskStatus.done.value,
            budget_usd=Decimal("1.00"),
            budget_max_steps=80,
            budget_max_seconds=1800,
            spent_usd=Decimal("0.012500"),
        )
        await uow.tasks.add(task)

    messages = await uow.messages.list_for_task(task.id)
    if not messages:
        await uow.messages.append(
            task_id=task.id,
            role=Role.user,
            content=task.prompt,
        )
        await uow.messages.append(
            task_id=task.id,
            role=Role.assistant,
            content="ดำเนินการวิเคราะห์ข้อมูลและจัดทำสรุปรายงานเรียบร้อยแล้ว",
        )

    events_seeded = 0
    if await uow.events.get_latest_seq(task.id) == 0:
        sample_events: tuple[tuple[EventType, dict[str, object]], ...] = (
            (EventType.task_started, {"mode": "fast"}),
            (
                EventType.plan_updated,
                {
                    "plan": {
                        "items": [
                            {"id": "1", "text": "อ่านข้อมูลตัวอย่าง", "status": "done"},
                            {"id": "2", "text": "สรุปผลภาษาไทย", "status": "done"},
                        ]
                    }
                },
            ),
            (
                EventType.thought,
                {"delta": None, "full": "กำลังตรวจสอบความถูกต้องของข้อมูลสรุป"},
            ),
            (
                EventType.task_done,
                {
                    "summary": "จัดทำสรุปรายงานตัวอย่างเสร็จสมบูรณ์",
                    "deliverables": [],
                    "assumptions": [],
                },
            ),
        )
        for etype, payload in sample_events:
            await uow.events.append(
                task_id=task.id,
                event_type=etype,
                payload=dict(payload),
            )
            events_seeded += 1

    await uow.flush()
    return DevSeedResult(
        user_id=user.id,
        task_id=task.id,
        events_seeded=events_seeded,
    )


async def main(database_url: str | None = None) -> DevSeedResult:
    """Connect to database, execute idempotent dev seed, and dispose engine."""
    engine = create_db_engine(database_url)
    factory = create_session_factory(engine)
    try:
        async with UnitOfWork(factory) as uow:
            return await seed_dev(uow)
    finally:
        await close_engine(engine)


if __name__ == "__main__":
    asyncio.run(main())

__all__ = [
    "DEV_API_KEY_PREFIX",
    "DEV_SAMPLE_TASK_ID",
    "DEV_USER_EMAIL",
    "DEV_USER_ID",
    "DevSeedResult",
    "main",
    "seed_dev",
]
