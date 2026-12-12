"""FastAPI router for SSRF-safe outbound webhook endpoints and delivery logs.

Callers: apps.api.app_factory and webhook_endpoints router unit tests.
Constraints: Requires https:// + ssrf_guard; signing secret shown once on create.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.db.repositories.webhook_repo import WebhookRepository
from packages.security.ssrf_guard import validate_url

router = APIRouter(tags=["webhooks"])


class CreateWebhookRequest(BaseModel):
    """Request to register a new outbound HTTPS webhook endpoint."""

    url: str = Field(min_length=1, max_length=2048)
    events: list[str] = Field(default_factory=list)


@router.get("/v1/webhooks/endpoints")
async def list_endpoints(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """List webhook endpoints owned by the authenticated user."""
    repo = WebhookRepository(uow.session)
    endpoints = await repo.list_endpoints("user", user.id)
    return {
        "items": [
            {
                "id": ep.id,
                "url": ep.url,
                "events": ep.events,
                "active": ep.active,
            }
            for ep in endpoints
        ]
    }


@router.post("/v1/webhooks/endpoints")
async def create_endpoint(
    body: CreateWebhookRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Register an HTTPS SSRF-validated webhook endpoint, returning secret once."""
    if not body.url.startswith("https://"):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Webhook URL must use https:// scheme"
        )
    validate_url(body.url)
    raw_secret = f"whsec_{secrets.token_urlsafe(24)}"
    secret_hash = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
    repo = WebhookRepository(uow.session)
    ep = await repo.create_endpoint(
        owner_type="user",
        owner_id=user.id,
        url=body.url,
        secret_hash=secret_hash,
        events=body.events,
    )
    return {
        "id": ep.id,
        "url": ep.url,
        "events": ep.events,
        "secret": raw_secret,
    }


@router.delete("/v1/webhooks/endpoints/{endpoint_id}")
async def delete_endpoint(
    endpoint_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, bool]:
    """Delete a user-owned webhook endpoint."""
    repo = WebhookRepository(uow.session)
    deleted = await repo.delete_endpoint(
        endpoint_id, owner_type="user", owner_id=user.id
    )
    return {"deleted": deleted}


@router.post("/v1/webhooks/endpoints/{endpoint_id}/test")
async def test_endpoint(
    endpoint_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Enqueue a test delivery for a user-owned webhook endpoint."""
    repo = WebhookRepository(uow.session)
    ep = await repo.get(endpoint_id)
    if ep is None or ep.owner_id != user.id:
        raise AppError(ErrorCode.NOT_FOUND_FILE, "Webhook endpoint not found")
    delivery = await repo.enqueue_delivery(endpoint_id=ep.id, event_id=new_ulid())
    return {"delivery_id": delivery.id, "status": delivery.status}


@router.get("/v1/webhooks/endpoints/{endpoint_id}/deliveries")
async def list_deliveries(
    endpoint_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """List recent delivery attempts for a user-owned webhook endpoint."""
    repo = WebhookRepository(uow.session)
    ep = await repo.get(endpoint_id)
    if ep is None or ep.owner_id != user.id:
        raise AppError(ErrorCode.NOT_FOUND_FILE, "Webhook endpoint not found")
    deliveries = await repo.list_deliveries(ep.id)
    return {
        "items": [
            {
                "id": d.id,
                "event_id": d.event_id,
                "attempt": d.attempt,
                "status": d.status,
                "response_code": d.response_code,
            }
            for d in deliveries
        ]
    }


@router.get("/v1/webhooks")
async def list_webhooks_alias(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> list[dict[str, Any]]:
    """List webhook endpoints as a flat array for the Web settings UI."""
    res = await list_endpoints(user=user, uow=uow)
    return list(res["items"])


@router.post("/v1/webhooks")
async def create_webhook_alias(
    body: CreateWebhookRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Register a webhook endpoint from the Web settings UI."""
    created = await create_endpoint(body=body, user=user, uow=uow)
    return {**created, "active": True}


@router.delete("/v1/webhooks/{endpoint_id}")
async def delete_webhook_alias(
    endpoint_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, bool]:
    """Delete a webhook endpoint from the Web settings UI."""
    return await delete_endpoint(endpoint_id=endpoint_id, user=user, uow=uow)


__all__ = ["router"]
