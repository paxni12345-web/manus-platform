"""Async repository for parameterized task templates.

Callers: API templates router, template instantiation service, and UnitOfWork.
Constraints: list_visible enforces public | org | user-private isolation.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.db.models.task_template import TaskTemplateModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class TemplateRepository(BaseRepo[TaskTemplateModel]):
    """Repository managing system, org, and user task templates."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, TaskTemplateModel)

    async def create(
        self,
        *,
        slug: str,
        title: str,
        prompt: str,
        owner_type: str = "user",
        owner_id: str | None = None,
        description: str = "",
        variables: Sequence[dict[str, Any]] = (),
        category: str = "general",
        visibility: str = "private",
        template_id: str | None = None,
    ) -> TaskTemplateModel:
        """Create a new task template."""
        tpl = TaskTemplateModel(
            id=template_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            slug=slug.strip(),
            title=title.strip(),
            description=description,
            prompt=prompt,
            variables=list(variables),
            category=category,
            visibility=visibility,
        )
        return await self.add(tpl)

    async def get_by_slug(self, slug: str) -> TaskTemplateModel | None:
        """Fetch a task template by its unique slug."""
        stmt = select(TaskTemplateModel).where(TaskTemplateModel.slug == slug.strip())
        return await self.session.scalar(stmt)

    async def list_visible(
        self,
        *,
        user_id: str,
        org_id: str | None = None,
        category: str | None = None,
    ) -> list[TaskTemplateModel]:
        """List templates visible to user_id (public, own private, and org)."""
        visibility_clauses = [
            TaskTemplateModel.visibility == "public",
            and_(
                TaskTemplateModel.owner_type == "user",
                TaskTemplateModel.owner_id == user_id,
            ),
        ]
        if org_id is not None:
            visibility_clauses.append(
                and_(
                    TaskTemplateModel.owner_type == "org",
                    TaskTemplateModel.owner_id == org_id,
                    TaskTemplateModel.visibility == "org",
                )
            )
        stmt = select(TaskTemplateModel).where(or_(*visibility_clauses))
        if category is not None:
            stmt = stmt.where(TaskTemplateModel.category == category)
        stmt = stmt.order_by(TaskTemplateModel.created_at.desc())
        return list((await self.session.scalars(stmt)).all())

    async def update_template(
        self,
        template_id: str,
        *,
        owner_type: str,
        owner_id: str,
        title: str | None = None,
        description: str | None = None,
        prompt: str | None = None,
        variables: Sequence[dict[str, Any]] | None = None,
        visibility: str | None = None,
    ) -> bool:
        """Update mutable fields of an owner-scoped template."""
        values: dict[str, Any] = {}
        if title is not None:
            values["title"] = title.strip()
        if description is not None:
            values["description"] = description
        if prompt is not None:
            values["prompt"] = prompt
        if variables is not None:
            values["variables"] = list(variables)
        if visibility is not None:
            values["visibility"] = visibility
        if not values:
            return False
        stmt = (
            update(TaskTemplateModel)
            .where(
                TaskTemplateModel.id == template_id,
                TaskTemplateModel.owner_type == owner_type,
                TaskTemplateModel.owner_id == owner_id,
            )
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def delete_template(
        self, template_id: str, *, owner_type: str, owner_id: str
    ) -> bool:
        """Delete an owner-scoped task template."""
        stmt = delete(TaskTemplateModel).where(
            TaskTemplateModel.id == template_id,
            TaskTemplateModel.owner_type == owner_type,
            TaskTemplateModel.owner_id == owner_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["TemplateRepository"]
