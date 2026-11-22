"""FastAPI router for `/v1/knowledge` (upload metadata, list, delete documents).

Callers: apps.api.routers, web knowledge UI, and unit tests.
Constraints: ADR-013 compliant; user-scoped document ownership.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/knowledge", tags=["knowledge"])


class KnowledgeDocCreateIn(BaseModel):
    """Metadata payload to queue a knowledge document for ingestion."""

    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(default="application/pdf")
    size_bytes: int = Field(ge=1, le=100 * 1024 * 1024)


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "knowledge_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.knowledge_store = created
    return created


@router.get("/documents")
def list_documents(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List knowledge documents owned by the authenticated user."""
    return {"documents": [v for v in store.values() if v.get("user_id") == user.id]}


@router.post("/documents")
def create_document(
    body: KnowledgeDocCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Register a knowledge document and queue it for ingestion."""
    did = f"doc-{len(store) + 1}"
    rec = {"id": did, "user_id": user.id, "status": "queued", **body.model_dump()}
    store[did] = rec
    return rec


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Delete a knowledge document owned by the authenticated user."""
    rec = store.get(doc_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Knowledge document not found")
    del store[doc_id]
    return {"deleted": True}


__all__ = ["KnowledgeDocCreateIn", "router"]
