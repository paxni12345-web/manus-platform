"""Async repository for uploaded knowledge base documents.

Callers: Knowledge ingestion worker, API knowledge router, and UnitOfWork.
Constraints: Scoped by (owner_type, owner_id); chunk_count >= 0.
"""

from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.db.models.document import DocumentModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class DocumentRepository(BaseRepo[DocumentModel]):
    """Repository managing knowledge document metadata and ingestion status."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, DocumentModel)

    async def create(
        self,
        *,
        owner_type: str,
        owner_id: str,
        title: str,
        mime: str,
        storage_key: str,
        status: str = "queued",
        doc_id: str | None = None,
    ) -> DocumentModel:
        """Create a new knowledge document record."""
        record = DocumentModel(
            id=doc_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            title=title.strip(),
            mime=mime.strip(),
            storage_key=storage_key,
            status=status,
            chunk_count=0,
        )
        return await self.add(record)

    async def set_status(
        self,
        doc_id: str,
        *,
        status: str,
        chunk_count: int | None = None,
    ) -> bool:
        """Update document ingestion status and optional chunk count."""
        values: dict[str, object] = {"status": status}
        if chunk_count is not None:
            values["chunk_count"] = max(0, chunk_count)
        stmt = (
            update(DocumentModel)
            .where(DocumentModel.id == doc_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def list_by_owner(
        self, owner_type: str, owner_id: str, *, status: str | None = None
    ) -> list[DocumentModel]:
        """List knowledge documents owned by owner_type/owner_id."""
        stmt = select(DocumentModel).where(
            DocumentModel.owner_type == owner_type,
            DocumentModel.owner_id == owner_id,
        )
        if status is not None:
            stmt = stmt.where(DocumentModel.status == status)
        stmt = stmt.order_by(DocumentModel.created_at.desc())
        return list((await self.session.scalars(stmt)).all())

    async def delete_document(
        self, doc_id: str, *, owner_type: str, owner_id: str
    ) -> bool:
        """Delete a document scoped to its owner."""
        stmt = delete(DocumentModel).where(
            DocumentModel.id == doc_id,
            DocumentModel.owner_type == owner_type,
            DocumentModel.owner_id == owner_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["DocumentRepository"]
