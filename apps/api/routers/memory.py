"""FastAPI router for `/v1/memory` and `/v1/memories` (CRUD, search, settings, export).

Callers: apps.api.routers, web memory UI (`use-memory.ts`), and unit tests.
Constraints: ADR-013 compliant; strictly scoped to authenticated user_id; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_current_user,
)
from apps.api.deps import (
    get_optional_uow as _optional_uow,
)
from packages.contracts.errors import AppError, ErrorCode
from packages.db.repositories.memory_repo import MemoryRepository

router = APIRouter(tags=["memory"])


class MemoryCreateIn(BaseModel):
    """Payload to save an explicit user memory."""

    content: str = Field(min_length=1, max_length=2000)
    category: str = Field(default="preference")
    source_task_id: str | None = None


class MemoryUpdateIn(BaseModel):
    """Payload to update an existing user memory."""

    content: str | None = Field(default=None, min_length=1, max_length=2000)
    category: str | None = None


class MemorySettingsIn(BaseModel):
    """Payload to toggle user memory persistence."""

    enabled: bool


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "memory_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.memory_store = created
    return created


def _get_settings_store(request: Request) -> dict[str, bool]:
    store = _state_attr(request, "memory_settings")
    if isinstance(store, dict):
        return store
    created: dict[str, bool] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.memory_settings = created
    return created


def _serialize_db_item(row: Any) -> dict[str, Any]:
    created = getattr(row, "created_at", None) or datetime.now(UTC)
    updated = getattr(row, "updated_at", None) or created
    return {
        "id": str(row.id),
        "user_id": str(row.owner_id),
        "content": str(row.text),
        "category": str(row.kind),
        "source_task_id": getattr(row, "source", None) or None,
        "created_at": (
            created.isoformat() if isinstance(created, datetime) else str(created)
        ),
        "updated_at": (
            updated.isoformat() if isinstance(updated, datetime) else str(updated)
        ),
    }


async def _list_user_memories(
    user_id: str, store: dict[str, dict[str, Any]], uow: Any | None
) -> list[dict[str, Any]]:
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = MemoryRepository(uow.session)
        rows = await repo.search_by_filters(scope="user", owner_id=user_id, limit=200)
        return [_serialize_db_item(r) for r in rows]
    return [v for v in store.values() if v.get("user_id") == user_id]


async def _create_user_memory(
    body: MemoryCreateIn,
    user_id: str,
    store: dict[str, dict[str, Any]],
    uow: Any | None,
) -> dict[str, Any]:
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = MemoryRepository(uow.session)
        row = await repo.add_item(
            scope="user",
            owner_id=user_id,
            kind=body.category,
            text=body.content,
            source=body.source_task_id or "",
        )
        return _serialize_db_item(row)
    now_iso = datetime.now(UTC).isoformat()
    mid = f"mem-{len(store) + 1}"
    rec = {
        "id": mid,
        "user_id": user_id,
        "content": body.content,
        "category": body.category,
        "source_task_id": body.source_task_id,
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    store[mid] = rec
    return rec


async def _delete_user_memory(
    memory_id: str,
    user_id: str,
    store: dict[str, dict[str, Any]],
    uow: Any | None,
) -> dict[str, bool]:
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = MemoryRepository(uow.session)
        deleted = await repo.soft_delete(memory_id, owner_id=user_id)
        if not deleted:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Memory item not found")
        return {"deleted": True}
    rec = store.get(memory_id)
    if rec is None or rec.get("user_id") != user_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Memory item not found")
    del store[memory_id]
    return {"deleted": True}


@router.get("/v1/memory")
async def list_memories_legacy(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, Any]:
    """List all memories belonging to the authenticated user."""
    return {"items": await _list_user_memories(user.id, store, uow)}


@router.post("/v1/memory")
async def create_memory_legacy(
    body: MemoryCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, Any]:
    """Save an explicit user memory item."""
    return await _create_user_memory(body, user.id, store, uow)


@router.delete("/v1/memory/{memory_id}")
async def delete_memory_legacy(
    memory_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, bool]:
    """Delete a memory item owned by the authenticated user."""
    return await _delete_user_memory(memory_id, user.id, store, uow)


@router.get("/v1/memories")
async def list_memories(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> list[dict[str, Any]]:
    """List all memories belonging to the authenticated user."""
    return await _list_user_memories(user.id, store, uow)


@router.get("/v1/memories/search")
async def search_memories(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
    q: Annotated[str, Query()] = "",
) -> list[dict[str, Any]]:
    """Search user memories by substring match on content or category."""
    items = await _list_user_memories(user.id, store, uow)
    needle = q.strip().lower()
    if not needle:
        return items
    return [
        m
        for m in items
        if needle in str(m.get("content", "")).lower()
        or needle in str(m.get("category", "")).lower()
    ]


@router.get("/v1/memories/settings")
def get_memory_settings(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    settings_store: Annotated[dict[str, bool], Depends(_get_settings_store)],
) -> dict[str, bool]:
    """Return memory-enabled preference for the authenticated user."""
    return {"enabled": settings_store.get(user.id, True)}


@router.patch("/v1/memories/settings")
def update_memory_settings(
    body: MemorySettingsIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    settings_store: Annotated[dict[str, bool], Depends(_get_settings_store)],
) -> dict[str, bool]:
    """Update memory-enabled preference for the authenticated user."""
    settings_store[user.id] = body.enabled
    return {"enabled": body.enabled}


@router.get("/v1/memories/export")
async def export_memories(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, Any]:
    """Export all memories belonging to the authenticated user."""
    items = await _list_user_memories(user.id, store, uow)
    return {"exported_at": datetime.now(UTC).isoformat(), "items": items}


@router.post("/v1/memories")
async def create_memory(
    body: MemoryCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, Any]:
    """Save an explicit user memory item."""
    return await _create_user_memory(body, user.id, store, uow)


@router.patch("/v1/memories/{memory_id}")
async def update_memory(
    memory_id: str,
    body: MemoryUpdateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, Any]:
    """Update content or category of an owned memory item."""
    if uow is not None and getattr(uow, "session", None) is not None:
        repo = MemoryRepository(uow.session)
        row = await repo.get(memory_id)
        if row is None or str(row.owner_id) != user.id or row.deleted_at is not None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Memory item not found")
        if body.content is not None:
            row.text = body.content
        if body.category is not None:
            row.kind = body.category
        return _serialize_db_item(row)
    rec = store.get(memory_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Memory item not found")
    if body.content is not None:
        rec["content"] = body.content
    if body.category is not None:
        rec["category"] = body.category
    rec["updated_at"] = datetime.now(UTC).isoformat()
    return rec


@router.delete("/v1/memories/{memory_id}")
async def delete_memory(
    memory_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    uow: Annotated[Any | None, Depends(_optional_uow)],
) -> dict[str, bool]:
    """Delete a memory item owned by the authenticated user."""
    return await _delete_user_memory(memory_id, user.id, store, uow)


__all__ = ["MemoryCreateIn", "MemorySettingsIn", "MemoryUpdateIn", "router"]
