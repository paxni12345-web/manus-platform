"""Idempotent billing plan seed script for free, pro, team, and enterprise tiers.

Callers: packages/db/seeds/dev_seed.py and database bootstrap CLI commands.
Constraints: Repeatable without duplicates; aligns defaults with $1.00/80/1800s.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import Any, Final

from sqlalchemy.exc import IntegrityError

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import PlanModel
from packages.db.unit_of_work import UnitOfWork

DEFAULT_PLANS: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "free",
        "name": "Free",
        "monthly_usd_quota": Decimal("10.00"),
        "max_concurrent_tasks": 2,
        "max_task_usd": Decimal("1.00"),
        "features": {
            "max_steps": 80,
            "max_seconds": 1800,
            "modes": ["fast", "deep"],
        },
    },
    {
        "id": "pro",
        "name": "Pro",
        "monthly_usd_quota": Decimal("100.00"),
        "max_concurrent_tasks": 5,
        "max_task_usd": Decimal("5.00"),
        "features": {
            "max_steps": 120,
            "max_seconds": 3600,
            "modes": ["fast", "deep"],
            "warm_pool": True,
        },
    },
    {
        "id": "team",
        "name": "Team",
        "monthly_usd_quota": Decimal("500.00"),
        "max_concurrent_tasks": 15,
        "max_task_usd": Decimal("10.00"),
        "features": {
            "max_steps": 160,
            "max_seconds": 5400,
            "modes": ["fast", "deep"],
            "warm_pool": True,
            "priority_queue": True,
        },
    },
    {
        "id": "enterprise",
        "name": "Enterprise",
        "monthly_usd_quota": Decimal("2500.00"),
        "max_concurrent_tasks": 50,
        "max_task_usd": Decimal("25.00"),
        "features": {
            "max_steps": 240,
            "max_seconds": 7200,
            "modes": ["fast", "deep"],
            "warm_pool": True,
            "priority_queue": True,
            "custom_sandbox": True,
        },
    },
)


def _apply_plan_fields(target: PlanModel, spec: dict[str, Any]) -> None:
    target.name = str(spec["name"])
    target.monthly_usd_quota = spec["monthly_usd_quota"]
    target.max_concurrent_tasks = int(spec["max_concurrent_tasks"])
    target.max_task_usd = spec["max_task_usd"]
    target.features = dict(spec["features"])


async def seed_plans(uow: UnitOfWork) -> list[PlanModel]:
    """Upsert default subscription plans inside an open UnitOfWork cleanly."""
    seeded: list[PlanModel] = []
    for spec in DEFAULT_PLANS:
        plan_id = str(spec["id"])
        existing = await uow.session.get(PlanModel, plan_id)
        if existing is not None:
            _apply_plan_fields(existing, spec)
            seeded.append(existing)
            continue

        plan = PlanModel(id=plan_id)
        _apply_plan_fields(plan, spec)
        try:
            async with uow.session.begin_nested():
                uow.session.add(plan)
                await uow.flush()
            seeded.append(plan)
        except IntegrityError:
            raced = await uow.session.get(PlanModel, plan_id)
            if raced is not None:
                _apply_plan_fields(raced, spec)
                seeded.append(raced)
    await uow.flush()
    return seeded


async def main(database_url: str | None = None) -> int:
    """Connect to the configured database, seed default plans, and close cleanly."""
    engine = create_db_engine(database_url)
    factory = create_session_factory(engine)
    try:
        async with UnitOfWork(factory) as uow:
            plans = await seed_plans(uow)
            return len(plans)
    finally:
        await close_engine(engine)


if __name__ == "__main__":
    asyncio.run(main())

__all__ = ["DEFAULT_PLANS", "main", "seed_plans"]
