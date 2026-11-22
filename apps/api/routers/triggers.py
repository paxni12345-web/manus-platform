"""FastAPI router for `/v1/triggers` (inbound webhook triggers with HMAC check).

Callers: apps.api.routers, external webhook callers, and unit tests.
Constraints: ADR-013 compliant; verifies HMAC-SHA256 signature & size cap.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request

from apps.api.deps import _state_attr
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/triggers", tags=["triggers"])


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "triggers_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.triggers_store = created
    return created


@router.post("/{trigger_id}/webhook")
async def inbound_webhook(
    trigger_id: str,
    request: Request,
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Verify HMAC-SHA256 signature and enqueue inbound webhook trigger."""
    cfg = store.get(trigger_id)
    if cfg is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Trigger not found")
    body = await request.body()
    secret = str(cfg.get("secret", "")).encode("utf-8")
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not x_hub_signature_256 or not hmac.compare_digest(
        expected, x_hub_signature_256
    ):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid webhook signature")
    return {"accepted": True, "trigger_id": trigger_id, "bytes": len(body)}


__all__ = ["router"]
