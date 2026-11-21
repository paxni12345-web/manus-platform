"""Async repository for installed progressive-disclosure skills.

Callers: Skills registry/installer, API skills router, and UnitOfWork.
Constraints: Enforces UniqueConstraint(owner_type, owner_id, name, version).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.skill import SkillModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class SkillRepository(BaseRepo[SkillModel]):
    """Repository managing installed skills per user, org, or system."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SkillModel)

    async def install(
        self,
        *,
        owner_type: str,
        owner_id: str,
        name: str,
        version: str,
        source: str,
        manifest: dict[str, Any],
        sha256: str,
        enabled: bool = True,
        skill_id: str | None = None,
    ) -> SkillModel:
        """Install a skill version for an owner, raising CONFLICT on duplicates."""
        record = SkillModel(
            id=skill_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            name=name.strip(),
            version=version.strip(),
            source=source,
            manifest=dict(manifest),
            sha256=sha256,
            enabled=enabled,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(record)
                await self.session.flush()
        except IntegrityError as exc:
            raise AppError(
                ErrorCode.SKILL_POLICY_REJECTED,
                f"Skill '{name}' version '{version}' is already installed",
            ) from exc
        return record

    async def uninstall(
        self, *, owner_type: str, owner_id: str, name: str, version: str | None = None
    ) -> int:
        """Uninstall a skill (or specific version) for an owner."""
        stmt = delete(SkillModel).where(
            SkillModel.owner_type == owner_type,
            SkillModel.owner_id == owner_id,
            SkillModel.name == name,
        )
        if version is not None:
            stmt = stmt.where(SkillModel.version == version)
        return cursor_rowcount(await self.session.execute(stmt))

    async def list_for_owner(
        self,
        owner_type: str,
        owner_id: str,
        *,
        include_disabled: bool = False,
    ) -> list[SkillModel]:
        """List installed skills for an owner."""
        stmt = select(SkillModel).where(
            SkillModel.owner_type == owner_type,
            SkillModel.owner_id == owner_id,
        )
        if not include_disabled:
            stmt = stmt.where(SkillModel.enabled.is_(True))
        stmt = stmt.order_by(SkillModel.name.asc(), SkillModel.created_at.desc())
        return list((await self.session.scalars(stmt)).all())

    async def get_by_name(
        self,
        owner_type: str,
        owner_id: str,
        name: str,
        *,
        version: str | None = None,
    ) -> SkillModel | None:
        """Fetch an installed skill by name (and optional version)."""
        stmt = select(SkillModel).where(
            SkillModel.owner_type == owner_type,
            SkillModel.owner_id == owner_id,
            SkillModel.name == name,
        )
        if version is not None:
            stmt = stmt.where(SkillModel.version == version)
        else:
            stmt = stmt.order_by(SkillModel.created_at.desc())
        return await self.session.scalar(stmt)

    async def set_enabled(
        self, *, owner_type: str, owner_id: str, name: str, enabled: bool
    ) -> bool:
        """Enable or disable an installed skill for an owner."""
        stmt = (
            update(SkillModel)
            .where(
                SkillModel.owner_type == owner_type,
                SkillModel.owner_id == owner_id,
                SkillModel.name == name,
            )
            .values(enabled=enabled)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["SkillRepository"]
