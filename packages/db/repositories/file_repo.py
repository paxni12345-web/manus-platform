"""Async repository for versioned task workspace files and deliverables.

Callers: API file/upload endpoints, sandbox artifact sync, and FinishPort.
Constraints: Validates workspace-relative paths; auto-increments version per path.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.db.models import FileModel, TaskModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, is_postgresql

_SQLITE_MAX_ATTEMPTS = 16


class FileRepository(BaseRepo[FileModel]):
    """Repository managing immutable file version history and deliverables."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FileModel)

    async def upsert_by_path(
        self,
        *,
        task_id: str,
        path: str,
        mime: str,
        size: int,
        storage_key: str,
        sha256: str | None = None,
        is_deliverable: bool = False,
        file_id: str | None = None,
    ) -> FileModel:
        """Insert a new file version for (task_id, path), incrementing version."""
        try:
            clean_path = validate_workspace_relative_path(path)
        except ValueError as exc:
            raise AppError(ErrorCode.PATH_TRAVERSAL, str(exc)) from exc

        if size < 0:
            raise AppError(ErrorCode.VALIDATION_ERROR, "File size must be >= 0")

        fid = file_id or new_ulid()
        if is_postgresql(self.session):
            next_ver = await self._next_version(task_id, clean_path, lock_task=True)
            return await self.add(
                self._build_file(
                    file_id=fid,
                    task_id=task_id,
                    path=clean_path,
                    version=next_ver,
                    mime=mime,
                    size=size,
                    storage_key=storage_key,
                    sha256=sha256,
                    is_deliverable=is_deliverable,
                )
            )

        last_exc: Exception | None = None
        for attempt in range(_SQLITE_MAX_ATTEMPTS):
            next_ver = await self._next_version(task_id, clean_path, lock_task=False)
            record = self._build_file(
                file_id=fid,
                task_id=task_id,
                path=clean_path,
                version=next_ver,
                mime=mime,
                size=size,
                storage_key=storage_key,
                sha256=sha256,
                is_deliverable=is_deliverable,
            )
            try:
                async with self.session.begin_nested():
                    self.session.add(record)
                    await self.session.flush()
                return record
            except (IntegrityError, OperationalError) as exc:
                last_exc = exc
                await asyncio.sleep(min(0.05, 0.002 * (attempt + 1)))

        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            f"Failed to upsert version for {clean_path!r}",
        ) from last_exc

    async def _next_version(
        self, task_id: str, clean_path: str, *, lock_task: bool
    ) -> int:
        task_stmt = select(TaskModel.id).where(TaskModel.id == task_id)
        if lock_task:
            task_stmt = task_stmt.with_for_update()
        if (await self.session.scalar(task_stmt)) is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found")
        max_ver = await self.session.scalar(
            select(func.coalesce(func.max(FileModel.version), 0)).where(
                FileModel.task_id == task_id,
                FileModel.path == clean_path,
            )
        )
        return int(max_ver or 0) + 1

    @staticmethod
    def _build_file(
        *,
        file_id: str,
        task_id: str,
        path: str,
        version: int,
        mime: str,
        size: int,
        storage_key: str,
        sha256: str | None,
        is_deliverable: bool,
    ) -> FileModel:
        return FileModel(
            id=file_id,
            task_id=task_id,
            path=path,
            version=version,
            mime=mime,
            size=size,
            storage_key=storage_key,
            sha256=sha256,
            is_deliverable=is_deliverable,
        )

    async def get_latest_by_path(self, task_id: str, path: str) -> FileModel | None:
        """Fetch the highest-versioned file record for (task_id, path)."""
        try:
            clean_path = validate_workspace_relative_path(path)
        except ValueError as exc:
            raise AppError(ErrorCode.PATH_TRAVERSAL, str(exc)) from exc
        stmt = (
            select(FileModel)
            .where(FileModel.task_id == task_id, FileModel.path == clean_path)
            .order_by(FileModel.version.desc())
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def list_by_task(
        self, task_id: str, *, latest_only: bool = True
    ) -> list[FileModel]:
        """List files for a task, returning either latest versions per path or all."""
        stmt = (
            select(FileModel)
            .where(FileModel.task_id == task_id)
            .order_by(FileModel.path.asc(), FileModel.version.desc())
        )
        rows = list((await self.session.scalars(stmt)).all())
        if not latest_only:
            return rows
        return _latest_per_path(rows)

    async def list_deliverables(self, task_id: str) -> list[FileModel]:
        """List the latest deliverable file versions produced for task_id."""
        stmt = (
            select(FileModel)
            .where(FileModel.task_id == task_id, FileModel.is_deliverable.is_(True))
            .order_by(FileModel.path.asc(), FileModel.version.desc())
        )
        rows = list((await self.session.scalars(stmt)).all())
        return _latest_per_path(rows)

    async def mark_deliverable(
        self, file_id: str, *, is_deliverable: bool = True
    ) -> FileModel:
        """Toggle deliverable flag for a specific file version, raising if missing."""
        stmt = (
            update(FileModel)
            .where(FileModel.id == file_id)
            .values(is_deliverable=is_deliverable)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"File {file_id!r} not found")
        updated = await self.session.scalar(
            select(FileModel)
            .where(FileModel.id == file_id)
            .execution_options(populate_existing=True)
        )
        if updated is None:
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"File {file_id!r} not found")
        return updated


def _latest_per_path(rows: list[FileModel]) -> list[FileModel]:
    """Keep the first (highest-version) row per workspace path."""
    seen: set[str] = set()
    latest: list[FileModel] = []
    for row in rows:
        if row.path not in seen:
            seen.add(row.path)
            latest.append(row)
    return latest


__all__ = ["FileRepository"]
