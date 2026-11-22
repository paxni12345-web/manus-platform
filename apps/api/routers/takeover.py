"""FastAPI router for `/v1/takeover` (state, activate, release, signed WS URL).

Callers: apps.api.routers, web TakeoverPanel, and unit tests.
Constraints: ADR-013 strictly enforced — NEVER imports packages.sandbox!
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.takeover import TakeoverState, validate_takeover_transition

router = APIRouter(prefix="/v1/takeover", tags=["takeover"])


def _get_sessions(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "takeover_sessions")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.takeover_sessions = created
    return created


def _mint_ws_url(task_id: str, user_id: str, *, ttl_s: int = 120) -> str:
    exp = int(time.time()) + ttl_s
    msg = f"{task_id}:{user_id}:{exp}".encode()
    sig = hmac.new(b"api-takeover-signing-key", msg, hashlib.sha256).hexdigest()
    qs = urlencode({"task_id": task_id, "user_id": user_id, "exp": exp, "sig": sig})
    return f"/v1/takeover/{task_id}/ws?{qs}"


@router.get("/{task_id}")
def get_takeover_state(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    sessions: Annotated[dict[str, dict[str, Any]], Depends(_get_sessions)],
) -> dict[str, Any]:
    """Return takeover session state for `task_id` if owned by `user`."""
    sess = sessions.get(task_id)
    if sess is None or sess.get("owner_user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Takeover session not found")
    return dict(sess)


@router.post("/{task_id}/activate")
def activate_takeover(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    sessions: Annotated[dict[str, dict[str, Any]], Depends(_get_sessions)],
) -> dict[str, Any]:
    """Transition `requested` -> `active` and return a short-TTL signed WS URL."""
    sess = sessions.get(task_id)
    if sess is None or sess.get("owner_user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Takeover session not found")
    cur = TakeoverState(sess["state"])
    nxt = validate_takeover_transition(cur, TakeoverState.active)
    sess["state"] = nxt.value
    return {"state": nxt.value, "ws_url": _mint_ws_url(task_id, user.id)}


@router.post("/{task_id}/release")
def release_takeover(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    sessions: Annotated[dict[str, dict[str, Any]], Depends(_get_sessions)],
) -> dict[str, Any]:
    """Transition `active`/`requested` -> `released`."""
    sess = sessions.get(task_id)
    if sess is None or sess.get("owner_user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Takeover session not found")
    cur = TakeoverState(sess["state"])
    nxt = validate_takeover_transition(cur, TakeoverState.released)
    sess["state"] = nxt.value
    return {"state": nxt.value}


__all__ = ["router"]
