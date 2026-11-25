"""FastAPI router for authenticated temporary sandbox preview proxies.

Callers: apps.api.app_factory, Web PreviewFrame UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox_ext2 import PreviewSpec

router = APIRouter(prefix="/v1/tasks", tags=["previews"])

_SAFE_SANDBOX_ATTR = "allow-scripts allow-forms"
_DEFAULT_TTL_SECONDS = 900


class CreatePreviewIn(BaseModel):
    """Payload to issue a signed temporary preview token for a task port."""

    port: int = Field(ge=1024, le=65535)
    target_url: str = Field(min_length=7, max_length=512)
    ttl_seconds: int = Field(default=_DEFAULT_TTL_SECONDS, ge=60, le=86400)


def _get_preview_store(request: Request) -> dict[str, dict[str, PreviewSpec]]:
    store = _state_attr(request, "previews_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, PreviewSpec]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.previews_store = created
    return created


def _get_task_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "branch_tasks_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.branch_tasks_store = created
    return created


def _get_signing_secret(request: Request) -> str:
    secret = _state_attr(request, "preview_signing_secret")
    if isinstance(secret, str) and secret:
        return secret
    generated = secrets.token_hex(32)
    if getattr(request, "app", None) is not None:
        request.app.state.preview_signing_secret = generated
    return generated


def _sign_token(secret: str, preview_id: str, nonce: str) -> str:
    sig = hmac.new(
        secret.encode(),
        f"{preview_id}:{nonce}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{preview_id}.{nonce}.{sig}"


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _require_task_owner(
    task_id: str,
    user: AuthenticatedUser,
    task_store: dict[str, dict[str, Any]],
) -> None:
    task = task_store.get(task_id)
    if task is not None and str(task.get("owner_id", "")) != user.id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "You do not have permission to access previews for this task.",
        )


@router.post("/{task_id}/previews")
def create_preview(
    task_id: str,
    body: CreatePreviewIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    task_store: Annotated[dict[str, dict[str, Any]], Depends(_get_task_store)],
    store: Annotated[dict[str, dict[str, PreviewSpec]], Depends(_get_preview_store)],
) -> dict[str, Any]:
    """Create a temporary preview proxy entry and return its signed one-time token."""
    _require_task_owner(task_id, user, task_store)
    preview_id = new_ulid()
    nonce = secrets.token_urlsafe(16)
    token = _sign_token(_get_signing_secret(request), preview_id, nonce)
    spec = PreviewSpec(
        preview_id=preview_id,
        task_id=task_id,
        owner_id=user.id,
        port=body.port,
        target_url=body.target_url,
        token_hash=_hash_token(token),
        expires_at=utc_now() + timedelta(seconds=body.ttl_seconds),
        sandbox_attr=_SAFE_SANDBOX_ATTR,
    )
    store.setdefault(task_id, {})[preview_id] = spec
    return {
        "preview": spec.model_dump(mode="json", exclude={"token_hash"}),
        "token": token,
    }


@router.get("/{task_id}/previews")
def list_previews(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    task_store: Annotated[dict[str, dict[str, Any]], Depends(_get_task_store)],
    store: Annotated[dict[str, dict[str, PreviewSpec]], Depends(_get_preview_store)],
) -> dict[str, Any]:
    """List active previews owned by the authenticated user for task_id."""
    _require_task_owner(task_id, user, task_store)
    items = [
        spec.model_dump(mode="json", exclude={"token_hash"})
        for spec in store.get(task_id, {}).values()
        if spec.owner_id == user.id
    ]
    return {"previews": items}


@router.get("/{task_id}/previews/{preview_id}")
def get_preview(
    task_id: str,
    preview_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, PreviewSpec]], Depends(_get_preview_store)],
    token: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    """Fetch a single preview after enforcing owner_id and optional signed token."""
    spec = store.get(task_id, {}).get(preview_id)
    if spec is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Preview {preview_id!r} not found.")
    if spec.owner_id != user.id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "You do not have permission to access this preview.",
        )
    if spec.expires_at <= utc_now():
        raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "Preview token has expired.")
    if token is not None and not hmac.compare_digest(
        _hash_token(token), spec.token_hash
    ):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid preview token.")
    return {"preview": spec.model_dump(mode="json", exclude={"token_hash"})}


@router.delete("/{task_id}/previews/{preview_id}")
def delete_preview(
    task_id: str,
    preview_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, PreviewSpec]], Depends(_get_preview_store)],
) -> dict[str, Any]:
    """Revoke and delete a preview owned by the authenticated user."""
    task_previews = store.get(task_id, {})
    spec = task_previews.get(preview_id)
    if spec is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Preview {preview_id!r} not found.")
    if spec.owner_id != user.id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "You do not have permission to delete this preview.",
        )
    del task_previews[preview_id]
    return {"deleted": True, "preview_id": preview_id}


__all__ = ["CreatePreviewIn", "router"]
