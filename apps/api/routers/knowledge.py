"""FastAPI router for `/v1/knowledge` (upload metadata, list, delete documents).

Callers: apps.api.routers, web knowledge UI (`use-knowledge.ts`), and unit tests.
Constraints: ADR-013 compliant; user-scoped document ownership; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_current_user,
    get_optional_uow,
)
from packages.contracts.errors import AppError, ErrorCode
from packages.db.repositories.document_repo import DocumentRepository

router = APIRouter(prefix="/v1/knowledge", tags=["knowledge"])


class KnowledgeDocCreateIn(BaseModel):
    """Metadata payload to queue a knowledge document for ingestion."""

    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(default="application/pdf")
    size_bytes: int = Field(ge=1, le=100 * 1024 * 1024)


class KnowledgeDocUploadIn(BaseModel):
    """Web UI payload to upload a knowledge document."""

    title: str = Field(min_length=1, max_length=255)
    filename: str = Field(min_length=1, max_length=255)
    mime: str = Field(default="text/plain")
    content: str = Field(min_length=1)


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "knowledge_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.knowledge_store = created
    return created


def _serialize_db_doc(row: Any) -> dict[str, Any]:
    created = getattr(row, "created_at", None) or datetime.now(UTC)
    storage_key = str(getattr(row, "storage_key", ""))
    filename = storage_key.rsplit("/", 1)[-1] if storage_key else str(row.title)
    return {
        "id": str(row.id),
        "user_id": str(row.owner_id),
        "title": str(row.title),
        "filename": filename,
        "mime": str(row.mime),
        "mime_type": str(row.mime),
        "size_bytes": 0,
        "chunk_count": int(getattr(row, "chunk_count", 0)),
        "status": str(row.status),
        "error_message": None,
        "created_at": (
            created.isoformat() if isinstance(created, datetime) else str(created)
        ),
    }


async def _list_docs(
    user_id: str, store: dict[str, dict[str, Any]], uow: Any | None
) -> list[dict[str, Any]]:
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = DocumentRepository(uow.session)
        rows = await repo.list_by_owner("user", user_id)
        return [_serialize_db_doc(r) for r in rows]
    return [v for v in store.values() if v.get("user_id") == user_id]


async def _create_doc_record(
    *,
    user_id: str,
    title: str,
    filename: str,
    mime: str,
    size_bytes: int,
    status: str,
    store: dict[str, dict[str, Any]],
    uow: Any | None,
) -> dict[str, Any]:
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = DocumentRepository(uow.session)
        row = await repo.create(
            owner_type="user",
            owner_id=user_id,
            title=title,
            mime=mime,
            storage_key=f"knowledge/{user_id}/{filename}",
            status=status,
        )
        rec = _serialize_db_doc(row)
        rec["size_bytes"] = size_bytes
        return rec
    did = f"doc-{len(store) + 1}"
    rec = {
        "id": did,
        "user_id": user_id,
        "title": title,
        "filename": filename,
        "mime": mime,
        "mime_type": mime,
        "size_bytes": size_bytes,
        "chunk_count": 0,
        "status": status,
        "error_message": None,
        "created_at": datetime.now(UTC).isoformat(),
    }
    store[did] = rec
    return rec


async def _delete_doc_record(
    doc_id: str,
    user_id: str,
    store: dict[str, dict[str, Any]],
    uow: Any | None,
) -> dict[str, bool]:
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = DocumentRepository(uow.session)
        deleted = await repo.delete_document(
            doc_id, owner_type="user", owner_id=user_id
        )
        if not deleted:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Knowledge document not found")
        return {"deleted": True}
    rec = store.get(doc_id)
    if rec is None or rec.get("user_id") != user_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Knowledge document not found")
    del store[doc_id]
    return {"deleted": True}


@router.get("/documents")
async def list_documents(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> dict[str, Any]:
    """List knowledge documents owned by the authenticated user."""
    return {"documents": await _list_docs(user.id, store, uow)}


@router.post("/documents")
async def create_document(
    body: KnowledgeDocCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> dict[str, Any]:
    """Register a knowledge document and queue it for ingestion."""
    return await _create_doc_record(
        user_id=user.id,
        title=body.filename,
        filename=body.filename,
        mime=body.mime_type,
        size_bytes=body.size_bytes,
        status="queued",
        store=store,
        uow=uow,
    )


@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> dict[str, bool]:
    """Delete a knowledge document owned by the authenticated user."""
    return await _delete_doc_record(doc_id, user.id, store, uow)


@router.get("/docs")
async def list_docs_alias(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> list[dict[str, Any]]:
    """List knowledge documents for the web UI."""
    return await _list_docs(user.id, store, uow)


@router.post("/docs")
async def upload_doc_alias(
    body: KnowledgeDocUploadIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> dict[str, Any]:
    """Upload a knowledge document from the web UI."""
    return await _create_doc_record(
        user_id=user.id,
        title=body.title,
        filename=body.filename,
        mime=body.mime,
        size_bytes=len(body.content.encode("utf-8")),
        status="pending",
        store=store,
        uow=uow,
    )


@router.delete("/docs/{doc_id}")
async def delete_doc_alias(
    doc_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(get_optional_uow)],
) -> dict[str, bool]:
    """Delete a knowledge document from the web UI."""
    return await _delete_doc_record(doc_id, user.id, store, uow)


__all__ = ["KnowledgeDocCreateIn", "KnowledgeDocUploadIn", "router"]
