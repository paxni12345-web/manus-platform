"""FastAPI router for telephony inbound/status webhooks and outbound calls.

Callers: apps.api.app_factory, telephony providers, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox; <= 300 LOC.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.realtime import CallDirection, CallState

router = APIRouter(prefix="/v1/telephony", tags=["telephony"])


class OutboundCallIn(BaseModel):
    """Payload to initiate an outbound telephony call."""

    from_ref: str = Field(min_length=2, max_length=128)
    to_ref: str = Field(min_length=2, max_length=128)
    campaign_id: str | None = Field(default=None, max_length=64)
    campaign_approved: bool = False
    ai_announced: bool = True


@dataclass(slots=True)
class TelephonyStore:
    """In-memory store for telephony call records and webhook secret."""

    calls: dict[str, dict[str, Any]] = field(default_factory=dict)
    webhook_secret: str = field(default_factory=lambda: secrets.token_hex(16))


def _get_store(request: Request) -> TelephonyStore:
    store = _state_attr(request, "telephony_store")
    if isinstance(store, TelephonyStore):
        return store
    created = TelephonyStore()
    if getattr(request, "app", None) is not None:
        request.app.state.telephony_store = created
    return created


def compute_telephony_signature(body: bytes, secret: str) -> str:
    """Compute hex HMAC-SHA256 signature for a telephony webhook payload."""
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def _verify_signature(body: bytes, signature: str | None, secret: str) -> None:
    if not signature or not signature.strip():
        raise AppError(
            ErrorCode.TRIGGER_SIGNATURE_INVALID,
            "Missing telephony webhook signature.",
        )
    expected = compute_telephony_signature(body, secret)
    provided = signature.removeprefix("sha256=").strip()
    if not hmac.compare_digest(expected, provided):
        raise AppError(
            ErrorCode.TRIGGER_SIGNATURE_INVALID,
            "Invalid telephony webhook signature.",
        )


@router.post("/webhooks/inbound")
async def inbound_call_webhook(
    request: Request,
    store: Annotated[TelephonyStore, Depends(_get_store)],
    x_telephony_signature: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Handle verified inbound telephony call webhook."""
    body = await request.body()
    _verify_signature(body, x_telephony_signature, store.webhook_secret)
    try:
        payload = json.loads(body.decode("utf-8"))
    except ValueError as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Malformed JSON webhook body."
        ) from exc

    call_id = str(payload.get("call_id") or new_ulid())
    record = {
        "call_id": call_id,
        "direction": CallDirection.inbound.value,
        "from_ref": str(payload.get("from_ref", "unknown")),
        "to_ref": str(payload.get("to_ref", "unknown")),
        "state": CallState.ringing.value,
        "duration_seconds": 0,
        "created_at": utc_now().isoformat(),
    }
    store.calls[call_id] = record
    return {"accepted": True, "call": record}


@router.post("/webhooks/status")
async def call_status_webhook(
    request: Request,
    store: Annotated[TelephonyStore, Depends(_get_store)],
    x_telephony_signature: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Handle verified telephony call state transition webhook."""
    body = await request.body()
    _verify_signature(body, x_telephony_signature, store.webhook_secret)
    try:
        payload = json.loads(body.decode("utf-8"))
    except ValueError as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Malformed JSON webhook body."
        ) from exc

    call_id = str(payload.get("call_id", ""))
    call = store.calls.get(call_id)
    if call is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Call record not found.")

    next_state = CallState(str(payload.get("state", call["state"])))
    call["state"] = next_state.value
    if "duration_seconds" in payload:
        call["duration_seconds"] = max(0, int(payload["duration_seconds"]))
    return {"accepted": True, "call": call}


@router.post("/calls/outbound")
def start_outbound_call(
    body: OutboundCallIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[TelephonyStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Initiate an outbound call; requires explicit campaign approval."""
    if not body.campaign_approved:
        raise AppError(
            ErrorCode.TOOL_NEEDS_APPROVAL,
            "Outbound telephony call requires campaign approval.",
        )
    call_id = new_ulid()
    record = {
        "call_id": call_id,
        "user_id": user.id,
        "direction": CallDirection.outbound.value,
        "from_ref": body.from_ref,
        "to_ref": body.to_ref,
        "campaign_id": body.campaign_id,
        "campaign_approved": True,
        "ai_announced": body.ai_announced,
        "state": CallState.ringing.value,
        "duration_seconds": 0,
        "created_at": utc_now().isoformat(),
    }
    store.calls[call_id] = record
    return record


__all__ = [
    "OutboundCallIn",
    "TelephonyStore",
    "compute_telephony_signature",
    "router",
]
