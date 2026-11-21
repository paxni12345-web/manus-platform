"""Idempotent seed script for Phase 2 extension feature flags (all default-OFF).

Callers: Database bootstrap CLI commands and unit tests.
Constraints: Inserts missing extension flags with enabled=False; preserves overrides.
"""

from __future__ import annotations

import asyncio
from typing import Final

from sqlalchemy.exc import IntegrityError

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.feature_flag import FeatureFlagModel
from packages.db.unit_of_work import UnitOfWork

DEFAULT_FLAG_KEYS: Final[tuple[str, ...]] = (
    "ext_connectors",
    "ext_mcp",
    "ext_memory",
    "ext_knowledge",
    "ext_scheduler",
    "ext_triggers",
    "ext_skills",
    "ext_docgen",
    "ext_media",
    "ext_wide_research",
    "ext_templates",
    "ext_takeover",
    "ext_notifications",
    "ext_pdpa",
    "ext_orgs",
)


async def seed_flags(uow: UnitOfWork) -> list[FeatureFlagModel]:
    """Ensure all extension feature flags exist, defaulting new rows to disabled."""
    seeded: list[FeatureFlagModel] = []
    for key in DEFAULT_FLAG_KEYS:
        existing = await uow.session.get(FeatureFlagModel, key)
        if existing is not None:
            seeded.append(existing)
            continue

        flag = FeatureFlagModel(key=key, enabled=False, rules={})
        try:
            async with uow.session.begin_nested():
                uow.session.add(flag)
                await uow.flush()
            seeded.append(flag)
        except IntegrityError:
            raced = await uow.session.get(FeatureFlagModel, key)
            if raced is not None:
                seeded.append(raced)
    await uow.flush()
    return seeded


async def main(database_url: str | None = None) -> int:
    """Connect to the configured database, seed default-off feature flags, and close."""
    engine = create_db_engine(database_url)
    factory = create_session_factory(engine)
    try:
        async with UnitOfWork(factory) as uow:
            flags = await seed_flags(uow)
            return len(flags)
    finally:
        await close_engine(engine)


if __name__ == "__main__":
    asyncio.run(main())

__all__ = ["DEFAULT_FLAG_KEYS", "main", "seed_flags"]
