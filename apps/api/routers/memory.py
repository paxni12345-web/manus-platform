"""FastAPI router for `/v1/memory` (list, create, forget user memories).

Callers: apps.api.routers, web memory UI, and unit tests.
Constraints: ADR-013 compliant; strictly scoped to authenticated user_id.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/memory", tags=["memory"])


class MemoryCreateIn(BaseModel):
    """Payload to save an explicit user memory."""

    content: str = Field(min_length=1, max_length=2000)
    category: str = Field(default="preference")


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "memory_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.memory_store = created
    return created


@router.get("")
def list_memories(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List all memories belonging to the authenticated user."""
    return {"items": [v for v in store.values() if v.get("user_id") == user.id]}


@router.post("")
def create_memory(
    body: MemoryCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Save an explicit user memory item."""
    mid = f"mem-{len(store) + 1}"
    rec = {"id": mid, "user_id": user.id, **body.model_dump()}
    store[mid] = rec
    return rec


@router.delete("/{memory_id}")
def delete_memory(
    memory_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Delete a memory item owned by the authenticated user."""
    rec = store.get(memory_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Memory item not found")
    del store[memory_id]
    return {"deleted": True}


__all__ = ["MemoryCreateIn", "router"]
