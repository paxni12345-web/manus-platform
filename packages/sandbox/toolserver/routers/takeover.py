"""Toolserver router for token-scoped browser takeover state, control, and WS stream.

Callers: packages/sandbox/toolserver/app.py and unit tests.
Constraints: Never imports packages.db or packages.config.secrets; <160 LOC.
"""

from __future__ import annotations

import hmac
from typing import Any

from fastapi import APIRouter, Header, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from packages.contracts.errors import AppError
from packages.contracts.takeover import InputEvent, TakeoverReason
from packages.sandbox.toolserver.services.input_injector import InputInjector
from packages.sandbox.toolserver.services.takeover_state import TakeoverStateMachine
from packages.sandbox.toolserver.services.vnc_server import VncServer


class TakeoverRequestIn(BaseModel):
    """Payload to open a takeover request."""

    task_id: str
    reason: TakeoverReason
    url: str = "about:blank"
    message: str = ""
    timeout_s: int = 300


def _verify_token(expected: str, provided: str | None) -> None:
    if expected and (not provided or not hmac.compare_digest(expected, provided)):
        raise HTTPException(status_code=401, detail="invalid_takeover_token")


def build_takeover_router(
    state_machine: TakeoverStateMachine,
    injector: InputInjector,
    vnc: VncServer,
    *,
    required_token: str = "",
) -> APIRouter:
    """Build `/takeover` REST + WebSocket router."""
    router = APIRouter(prefix="/takeover", tags=["takeover"])

    @router.get("/state")
    def get_state(
        x_takeover_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _verify_token(required_token, x_takeover_token)
        sess = state_machine.session
        if sess is None:
            return {"state": None, "view_only": vnc.view_only}
        return {
            "state": sess.request.state.value,
            "task_id": sess.request.task_id,
            "reason": sess.request.reason.value,
            "url": sess.request.url,
            "expires_at": sess.request.expires_at.isoformat(),
            "view_only": vnc.view_only,
        }

    @router.post("/request")
    def request_takeover(
        body: TakeoverRequestIn,
        x_takeover_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _verify_token(required_token, x_takeover_token)
        try:
            sess = state_machine.request_takeover(
                task_id=body.task_id,
                reason=body.reason,
                url=body.url,
                message=body.message,
                timeout_s=body.timeout_s,
            )
        except AppError as exc:
            raise HTTPException(status_code=409, detail=exc.message) from exc
        return {"state": sess.request.state.value, "task_id": sess.request.task_id}

    @router.post("/activate")
    def activate_takeover(
        x_takeover_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _verify_token(required_token, x_takeover_token)
        try:
            sess = state_machine.activate()
        except AppError as exc:
            raise HTTPException(status_code=409, detail=exc.message) from exc
        vnc.set_takeover_active(True)
        return {"state": sess.request.state.value, "view_only": vnc.view_only}

    @router.post("/release")
    def release_takeover(
        x_takeover_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _verify_token(required_token, x_takeover_token)
        try:
            sess = state_machine.release()
        except AppError as exc:
            raise HTTPException(status_code=409, detail=exc.message) from exc
        vnc.set_takeover_active(False)
        return {"state": sess.request.state.value, "view_only": vnc.view_only}

    @router.websocket("/ws")
    async def takeover_ws(websocket: WebSocket) -> None:
        tok = websocket.query_params.get("token") or websocket.headers.get(
            "x-takeover-token"
        )
        if required_token and (not tok or not hmac.compare_digest(required_token, tok)):
            await websocket.close(code=4401)
            return
        await websocket.accept()
        try:
            while True:
                data = await websocket.receive_json()
                ev = InputEvent.model_validate(data)
                accepted = await injector.inject(ev)
                await websocket.send_json({"ok": accepted, "seq": ev.seq})
        except (WebSocketDisconnect, AppError):
            await websocket.close()

    return router
