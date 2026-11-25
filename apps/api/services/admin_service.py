"""Centralized admin service enforcing audit logging on every state-changing action."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol

from apps.api.deps import AuthenticatedUser as _U
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxStatus
from packages.contracts.task import TERMINAL_TASK_STATUSES, TaskStatus
from packages.platform.feature_flags.service import FeatureFlagService as _FS
from packages.platform.feature_flags.store import FlagRecord
from packages.platform.kill_switch import KillSwitch as _KS
from packages.platform.kill_switch import KillSwitchState
from packages.platform.maintenance_mode import MaintenanceMode as _MM
from packages.platform.maintenance_mode import MaintenanceState

_KS_TGT, _MAINT_TGT = "platform:kill_switch", "platform:maintenance"
_IE, _STOP = ErrorCode.INTERNAL_ERROR, SandboxStatus.stopped
_SBX_NA, _CANC = ErrorCode.SANDBOX_UNAVAILABLE, TaskStatus.cancelled


class DlqLike(Protocol):
    """Minimal structural protocol for dead-letter queue inspection and replay."""

    async def list_entries(self, *, count: int = 50) -> list[Any]: ...
    async def replay(self, dlq_id: str, *, reset_attempt: bool = False) -> str: ...


@dataclass(frozen=True, slots=True)
class ImpersonationSession:
    """Read-only admin impersonation session metadata."""

    token: str
    target_user_id: str
    admin_id: str
    read_only: bool
    expires_at: datetime


def _apply_changes(obj: Any, **fields: Any) -> dict[str, Any]:
    changes: dict[str, Any] = {}
    for name, val in fields.items():
        if val is None:
            continue
        prev = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        changes[name] = {"from": prev, "to": val}
        if isinstance(obj, dict):
            obj[name] = val
        else:
            setattr(obj, name, val)
    return changes


def _must[T](val: T | None, msg: str, code: ErrorCode = ErrorCode.NOT_FOUND_TASK) -> T:
    if val is None:
        raise AppError(code, msg)
    return val


class AdminService:
    """Coordinates state-changing admin operations with mandatory audit logging."""

    async def record_audit(
        self,
        uow: Any,
        *,
        actor_id: str,
        action: str,
        target: str,
        meta: dict[str, Any] | None = None,
        ip: str | None = None,
    ) -> None:
        """Persist an immutable audit log record via UnitOfWork."""
        audit: Any = getattr(uow, "audit", None)
        if audit is None:
            raise AppError(_IE, "Audit repository is required.")
        p = dict(meta or {})
        if hasattr(audit, "record"):
            await audit.record(actor_id, action, target, p, ip)
        elif hasattr(audit, "append"):
            await audit.append(
                actor=actor_id, action=action, target=target, meta=p, ip=ip
            )
        else:
            raise AppError(_IE, "Audit repository missing record/append.")

    async def _log(
        self, uow: Any, admin: _U, act: str, tgt: str, ip: str | None, m: dict[str, Any]
    ) -> None:
        await self.record_audit(
            uow, actor_id=admin.id, action=act, target=tgt, meta=m, ip=ip
        )

    async def update_user(
        self,
        uow: Any,
        *,
        admin: _U,
        user_id: str,
        role: str | None = None,
        plan_id: str | None = None,
        is_active: bool | None = None,
        ip: str | None = None,
    ) -> Any:
        user = _must(await uow.users.get(user_id), f"User {user_id!r} not found.")
        ch = _apply_changes(user, role=role, plan_id=plan_id, is_active=is_active)
        await self._log(uow, admin, "admin.update_user", user_id, ip, {"changes": ch})
        return user

    async def impersonate_readonly(
        self,
        uow: Any,
        *,
        admin: _U,
        user_id: str,
        reason: str,
        ttl_minutes: int = 15,
        ip: str | None = None,
    ) -> ImpersonationSession:
        user = _must(await uow.users.get(user_id), f"User {user_id!r} not found.")
        now = utc_now()
        exp = now + timedelta(minutes=ttl_minutes)
        raw = f"{admin.id}:{user_id}:{now.isoformat()}:{reason}".encode()
        digest = hashlib.sha256(raw).hexdigest()[:32]
        m = {"reason": reason, "read_only": True, "expires_at": exp.isoformat()}
        await self._log(uow, admin, "admin.impersonate_readonly", user_id, ip, m)
        uid = str(getattr(user, "id", user_id))
        return ImpersonationSession(f"imp_ro_{digest}", uid, admin.id, True, exp)

    async def update_org(
        self,
        uow: Any,
        *,
        admin: _U,
        org_id: str,
        name: str | None = None,
        plan_id: str | None = None,
        sso_enforced: bool | None = None,
        orgs_store: dict[str, Any] | None = None,
        ip: str | None = None,
    ) -> Any:
        orgs: Any = getattr(uow, "orgs", None)
        if orgs is not None and hasattr(orgs, "get"):
            raw = await orgs.get(org_id)
        else:
            raw = (orgs_store or {}).get(org_id)
        org = _must(raw, f"Organization {org_id!r} not found.")
        ch = _apply_changes(org, name=name, plan_id=plan_id, sso_enforced=sso_enforced)
        await self._log(uow, admin, "admin.update_org", org_id, ip, {"changes": ch})
        return org

    async def kill_task(
        self,
        uow: Any,
        *,
        admin: _U,
        task_id: str,
        reason: str = "",
        ip: str | None = None,
    ) -> tuple[TaskStatus, bool]:
        task = _must(await uow.tasks.get(task_id), f"Task {task_id!r} not found.")
        cur = TaskStatus(str(task.status))
        final = cur
        if cur not in TERMINAL_TASK_STATUSES:
            upd = await uow.tasks.transition(task.id, cur, _CANC)
            final = TaskStatus(str(upd.status)) if upd is not None else _CANC
        sbx_id = getattr(task, "sandbox_id", None)
        sbxs: Any = getattr(uow, "sandboxes", None)
        if sbx_id and sbxs is not None and hasattr(sbxs, "set_status"):
            await sbxs.set_status(sbx_id, _STOP)
        m = {"previous_status": cur.value, "sandbox_id": sbx_id, "reason": reason}
        await self._log(uow, admin, "admin.kill_task", str(task.id), ip, m)
        return final, True

    async def terminate_sandbox(
        self,
        uow: Any,
        *,
        admin: _U,
        sandbox_id: str,
        reason: str = "",
        ip: str | None = None,
    ) -> Any:
        res = await uow.sandboxes.set_status(sandbox_id, _STOP)
        sbx = _must(res, f"Sandbox {sandbox_id!r} not found.", _SBX_NA)
        m = {"reason": reason, "status": _STOP.value}
        await self._log(uow, admin, "admin.terminate_sandbox", sandbox_id, ip, m)
        return sbx

    async def set_feature_flag(
        self,
        uow: Any,
        *,
        admin: _U,
        flag_service: _FS,
        key: str,
        enabled: bool,
        rules: dict[str, Any] | None = None,
        ip: str | None = None,
    ) -> FlagRecord:
        rec = await flag_service.set_flag(key, enabled=enabled, rules=rules)
        if hasattr(uow, "flags") and hasattr(uow.flags, "set_flag"):
            await uow.flags.set_flag(key, enabled=enabled, rules=rules)
        m = {"enabled": enabled, "rules": dict(rules or {})}
        await self._log(uow, admin, "admin.set_flag", key, ip, m)
        return rec

    async def decide_moderation(
        self,
        uow: Any,
        *,
        admin: _U,
        queue: dict[str, dict[str, Any]],
        item_id: str,
        decision: str,
        reason: str = "",
        ip: str | None = None,
    ) -> dict[str, Any]:
        item = _must(queue.get(item_id), f"Moderation item {item_id!r} not found.")
        prev = str(item.get("status", "pending"))
        now = utc_now().isoformat()
        item.update(status=decision, decided_by=admin.id, reason=reason, decided_at=now)
        m = {"previous_status": prev, "decision": decision, "reason": reason}
        await self._log(uow, admin, "admin.moderation_decision", item_id, ip, m)
        return item

    async def set_kill_switch(
        self,
        uow: Any,
        *,
        admin: _U,
        kill_switch: _KS,
        disable_new_tasks: bool | None = None,
        disable_all_connectors: bool | None = None,
        tool_name: str | None = None,
        tool_disabled: bool | None = None,
        reason: str = "",
        ip: str | None = None,
    ) -> KillSwitchState:
        ks = kill_switch
        if disable_new_tasks is not None:
            await ks.set_new_tasks_disabled(disable_new_tasks, reason=reason)
        if disable_all_connectors is not None:
            await ks.set_connectors_disabled(disable_all_connectors, reason=reason)
        if tool_name is not None and tool_disabled is not None:
            await ks.set_tool_disabled(tool_name, disabled=tool_disabled)
        st = await kill_switch.get_state()
        m = {
            "disable_new_tasks": st.disable_new_tasks,
            "disable_all_connectors": st.disable_all_connectors,
            "disabled_tools": sorted(st.disabled_tools),
            "reason": reason,
        }
        await self._log(uow, admin, "admin.kill_switch", _KS_TGT, ip, m)
        return st

    async def set_maintenance_mode(
        self,
        uow: Any,
        *,
        admin: _U,
        maintenance: _MM,
        enabled: bool,
        message: str | None = None,
        ip: str | None = None,
    ) -> MaintenanceState:
        await maintenance.set_enabled(enabled, message=message)
        st = await maintenance.get_state()
        m = {"enabled": st.enabled, "message": st.message}
        await self._log(uow, admin, "admin.maintenance_mode", _MAINT_TGT, ip, m)
        return st

    async def replay_dlq(
        self,
        uow: Any,
        *,
        admin: _U,
        dlq: DlqLike,
        dlq_id: str,
        reset_attempt: bool = False,
        ip: str | None = None,
    ) -> str:
        sid = await dlq.replay(dlq_id, reset_attempt=reset_attempt)
        m = {"new_stream_id": sid, "reset_attempt": reset_attempt}
        await self._log(uow, admin, "admin.dlq_replay", dlq_id, ip, m)
        return sid


__all__ = ["AdminService", "DlqLike", "ImpersonationSession"]
