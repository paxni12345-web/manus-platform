"""FastAPI router for POST /v1/webhooks/billing with HMAC signature verification.

Callers: apps.api.main, external billing providers, and webhook unit tests.
Constraints: Rejects missing or invalid signatures with 401 before payload mutation.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from pydantic import ValidationError

from apps.api.deps import _state_attr, get_app_settings, get_uow
from apps.api.services.billing_service import (
    BillingService,
    get_webhook_secret,
    verify_webhook_signature,
)
from packages.config.settings import Settings
from packages.contracts.api import BillingWebhookEvent, OkResponse
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/webhooks", tags=["webhooks"])


def get_billing_service(request: Request) -> BillingService:
    """Resolve shared BillingService from app state or create default instance."""
    if (svc := _state_attr(request, "billing_service")) is not None:
        return svc  # type: ignore[no-any-return]
    redis = _state_attr(request, "redis")
    svc = BillingService(redis_client=redis)
    if hasattr(getattr(request, "app", None), "state"):
        request.app.state.billing_service = svc
    return svc


@router.post("/billing", response_model=OkResponse)
async def handle_billing_webhook(
    request: Request,
    uow: Annotated[Any, Depends(get_uow)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    service: Annotated[BillingService, Depends(get_billing_service)],
    x_billing_signature: Annotated[str | None, Header()] = None,
    x_webhook_signature: Annotated[str | None, Header()] = None,
    stripe_signature: Annotated[str | None, Header()] = None,
) -> OkResponse:
    """Verify HMAC signature and apply idempotent subscription plan update."""
    raw_body = await request.body()
    secret = get_webhook_secret(settings)
    sig = x_billing_signature or x_webhook_signature or stripe_signature
    verify_webhook_signature(raw_body, sig, secret)

    try:
        event = BillingWebhookEvent.model_validate_json(raw_body)
    except ValidationError as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Invalid billing webhook payload.",
            details={"errors": exc.errors()},
        ) from exc

    ip = request.client.host if request.client else None
    await service.process_webhook_event(uow, event, ip=ip)
    return OkResponse(ok=True)


__all__ = ["get_billing_service", "handle_billing_webhook", "router"]
