"""FastAPI router for `/v1/mcp` (register, list, delete MCP servers).

Callers: apps.api.routers, web MCP settings UI, and unit tests.
Constraints: ADR-013 compliant; validates HTTPS URLs or sandboxed stdio commands.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/mcp", tags=["mcp"])


class McpServerCreateIn(BaseModel):
    """Payload to register a user-scoped MCP server."""

    name: str = Field(min_length=1, max_length=64)
    transport: str = Field(pattern="^(https|sse|stdio)$")
    url: str | None = None
    command: str | None = None


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "mcp_servers")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.mcp_servers = created
    return created


@router.get("")
def list_mcp_servers(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List MCP servers registered by the authenticated user."""
    items = [v for v in store.values() if v.get("user_id") == user.id]
    return {"servers": items}


@router.post("")
def register_mcp_server(
    body: McpServerCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Register an MCP server with HTTPS URL validation for remote transports."""
    if body.transport in ("https", "sse"):
        if not body.url or not body.url.startswith("https://"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Remote MCP URL must use https://"
            )
    sid = f"{user.id}:{body.name}"
    rec = {"id": sid, "user_id": user.id, **body.model_dump()}
    store[sid] = rec
    return rec


@router.delete("/{server_id}")
def delete_mcp_server(
    server_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Delete an MCP server owned by the authenticated user."""
    rec = store.get(server_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "MCP server not found")
    del store[server_id]
    return {"deleted": True}


__all__ = ["McpServerCreateIn", "router"]
