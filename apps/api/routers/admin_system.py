"""Admin system control router: kill-switch, maintenance mode, and DLQ replay.

Callers: apps.api.main, incident response CLI, and admin system unit tests.
Constraints: Super-admin required; mutations audited via AdminService; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_uow, require_admin
from apps.api.services.admin_service import AdminService, DlqLike
from packages.contracts.errors import AppError, ErrorCode
from packages.platform.kill_switch import KillSwitch
from packages.platform.maintenance_mode import MaintenanceMode

router = APIRouter(prefix="/v1/admin", tags=["admin-system"])


class KillSwitchIn(BaseModel):
    """Payload to update global kill switch controls."""

    enabled: bool | None = None
    disable_new_tasks: bool | None = None
    disable_all_connectors: bool | None = None
    tool_name: str | None = None
    tool_disabled: bool | None = None
    reason: str = Field(default="", max_length=500)


class KillSwitchOut(BaseModel):
    """Current global kill switch state."""

    ok: bool = True
    enabled: bool = False
    disable_new_tasks: bool
    disable_all_connectors: bool
    disabled_tools: list[str]
    reason: str


class MaintenanceIn(BaseModel):
    """Payload to toggle platform maintenance mode."""

    enabled: bool
    message: str | None = Field(default=None, max_length=500)


class MaintenanceOut(BaseModel):
    """Current maintenance mode state."""

    ok: bool = True
    enabled: bool
    message: str


class DlqEntryOut(BaseModel):
    """Serialized dead-letter queue entry."""

    dlq_id: str
    original_message_id: str
    reason: str
    error_code: str | None = None
    attempts: int
    failed_at: datetime


class DlqReplayIn(BaseModel):
    """Optional replay options."""

    reset_attempt: bool = False


class DlqReplayOut(BaseModel):
    """Result of replaying a DLQ message."""

    ok: bool = True
    dlq_id: str
    new_stream_id: str
    replayed: bool = True


def require_super_admin(
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    x_super_admin_token: Annotated[str | None, Header()] = None,
) -> AuthenticatedUser:
    """Enforce elevated super-admin authorization beyond standard admin role."""
    if bool(getattr(user, "is_super_admin", False)):
        return user
    super_ids = _state_attr(request, "super_admin_ids")
    if isinstance(super_ids, set | frozenset | list | tuple) and user.id in super_ids:
        return user
    configured_token = _state_attr(request, "super_admin_token")
    if (
        isinstance(configured_token, str)
        and configured_token
        and x_super_admin_token == configured_token
    ):
        return user
    raise AppError(ErrorCode.AUTH_FORBIDDEN, "Super-admin privileges required.")


def _get_kill_switch(request: Request) -> KillSwitch:
    ks = _state_attr(request, "kill_switch")
    if isinstance(ks, KillSwitch):
        return ks
    created = KillSwitch()
    if getattr(request, "app", None) is not None:
        request.app.state.kill_switch = created
    return created


def _get_maintenance_mode(request: Request) -> MaintenanceMode:
    mm = _state_attr(request, "maintenance_mode")
    if isinstance(mm, MaintenanceMode):
        return mm
    created = MaintenanceMode()
    if getattr(request, "app", None) is not None:
        request.app.state.maintenance_mode = created
    return created


def _get_dlq(request: Request) -> DlqLike:
    dlq = _state_attr(request, "dlq")
    if dlq is not None and hasattr(dlq, "list_entries") and hasattr(dlq, "replay"):
        return dlq  # type: ignore[no-any-return]
    raise AppError(
        ErrorCode.INTERNAL_ERROR, "Dead-letter queue backend is not configured."
    )


@router.post("/kill-switch", response_model=KillSwitchOut)
@router.post("/system/kill-switch", response_model=KillSwitchOut)
async def admin_set_kill_switch(
    body: KillSwitchIn,
    request: Request,
    admin: Annotated[AuthenticatedUser, Depends(require_super_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> KillSwitchOut:
    """Update emergency kill-switch controls (super-admin only)."""
    ks = _get_kill_switch(request)
    svc = AdminService()
    disable_tasks = (
        body.disable_new_tasks if body.disable_new_tasks is not None else body.enabled
    )
    state = await svc.set_kill_switch(
        uow,
        admin=admin,
        kill_switch=ks,
        disable_new_tasks=disable_tasks,
        disable_all_connectors=body.disable_all_connectors,
        tool_name=body.tool_name,
        tool_disabled=body.tool_disabled,
        reason=body.reason,
    )
    return KillSwitchOut(
        enabled=state.disable_new_tasks,
        disable_new_tasks=state.disable_new_tasks,
        disable_all_connectors=state.disable_all_connectors,
        disabled_tools=sorted(state.disabled_tools),
        reason=state.reason,
    )


@router.post("/maintenance", response_model=MaintenanceOut)
@router.post("/system/maintenance", response_model=MaintenanceOut)
async def admin_set_maintenance(
    body: MaintenanceIn,
    request: Request,
    admin: Annotated[AuthenticatedUser, Depends(require_super_admin)],
    uow: Annotated[Any, Depends(get_uow)],
) -> MaintenanceOut:
    """Enable or disable read-only maintenance mode (super-admin only)."""
    mm = _get_maintenance_mode(request)
    svc = AdminService()
    state = await svc.set_maintenance_mode(
        uow,
        admin=admin,
        maintenance=mm,
        enabled=body.enabled,
        message=body.message,
    )
    return MaintenanceOut(enabled=state.enabled, message=state.message)


@router.get("/dlq", response_model=list[DlqEntryOut])
async def admin_list_dlq(
    request: Request,
    admin: Annotated[AuthenticatedUser, Depends(require_super_admin)],
    count: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[DlqEntryOut]:
    """List dead-letter queue entries (super-admin only)."""
    _ = admin
    dlq = _get_dlq(request)
    entries = await dlq.list_entries(count=count)
    return [
        DlqEntryOut(
            dlq_id=str(e.dlq_id),
            original_message_id=str(getattr(e, "original_message_id", "")),
            reason=str(getattr(e, "reason", "unknown")),
            error_code=getattr(e, "error_code", None),
            attempts=int(getattr(e, "attempts", 0)),
            failed_at=getattr(e, "failed_at", None) or datetime.now(UTC),
        )
        for e in entries
    ]


@router.get("/system/dlq")
async def admin_list_system_dlq(
    request: Request,
    admin: Annotated[AuthenticatedUser, Depends(require_super_admin)],
    count: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, list[DlqEntryOut]]:
    """List dead-letter queue entries wrapped in `{items}` for Admin UI."""
    items = await admin_list_dlq(request=request, admin=admin, count=count)
    return {"items": items}


@router.post("/dlq/{dlq_id}/replay", response_model=DlqReplayOut)
@router.post("/system/dlq/{dlq_id}/replay", response_model=DlqReplayOut)
async def admin_replay_dlq(
    dlq_id: str,
    request: Request,
    admin: Annotated[AuthenticatedUser, Depends(require_super_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    body: DlqReplayIn | None = None,
) -> DlqReplayOut:
    """Replay a dead-letter queue entry back to the task stream (super-admin only)."""
    dlq = _get_dlq(request)
    svc = AdminService()
    reset = body.reset_attempt if body is not None else False
    new_stream_id = await svc.replay_dlq(
        uow, admin=admin, dlq=dlq, dlq_id=dlq_id, reset_attempt=reset
    )
    return DlqReplayOut(dlq_id=dlq_id, new_stream_id=new_stream_id)


__all__ = [
    "DlqEntryOut",
    "DlqReplayIn",
    "DlqReplayOut",
    "KillSwitchIn",
    "KillSwitchOut",
    "MaintenanceIn",
    "MaintenanceOut",
    "admin_list_dlq",
    "admin_replay_dlq",
    "admin_set_kill_switch",
    "admin_set_maintenance",
    "require_super_admin",
    "router",
]
