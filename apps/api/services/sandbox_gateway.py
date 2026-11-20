"""API-side gateway to task sandboxes for file reads, port proxies, and browser frames.

Callers: apps.api.routers.*, preview proxy handlers, and service unit tests.
Constraints: Enforces strict task ownership (404 on cross-user access) and path guards.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from apps.api.services.event_stream import row_to_event
from packages.config.settings import Settings, get_settings
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.sandbox import SandboxStatus
from packages.security.path_guard import resolve_in_workspace, validate_relative_path
from packages.security.signed_urls import (
    SignedUrlVerification,
    sign_url,
    validate_signed_url,
)

MIN_EXPOSE_PORT = 1024
MAX_EXPOSE_PORT = 65535


@dataclass(frozen=True, slots=True)
class PreviewAccessGrant:
    """Signed preview URL and metadata for an exposed sandbox port."""

    task_id: str
    sandbox_id: str
    port: int
    preview_url: str
    expires_at: datetime


def _gateway_secret(settings: Settings) -> str:
    sec = settings.sandbox.token_secret or settings.auth.jwt_secret
    if sec is None or not sec.get_secret_value().strip():
        return "dev-fallback-sandbox-gateway-secret-32b!"
    return sec.get_secret_value()


class SandboxGateway:
    """Mediates tenant-authorized API access to isolated task sandboxes."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        sandbox_files: dict[tuple[str, str], bytes] | None = None,
    ) -> None:
        self._settings = settings
        self._files: dict[tuple[str, str], bytes] = (
            sandbox_files if sandbox_files is not None else {}
        )

    def _cfg(self) -> Settings:
        return self._settings or get_settings()

    async def verify_task_sandbox_access(
        self, uow: Any, *, task_id: str, user_id: str
    ) -> tuple[Any, Any]:
        """Verify `user_id` owns `task_id` and return `(task, sandbox)`."""
        task = await uow.tasks.get_for_user(task_id, user_id)
        if task is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")
        sbx_id = getattr(task, "sandbox_id", None)
        if not sbx_id:
            raise AppError(
                ErrorCode.SANDBOX_UNAVAILABLE,
                f"Task {task_id!r} does not have an attached sandbox.",
            )
        sandbox = await uow.sandboxes.get(sbx_id) if hasattr(uow, "sandboxes") else None
        if sandbox is None:
            raise AppError(
                ErrorCode.SANDBOX_UNAVAILABLE, f"Sandbox {sbx_id!r} is unavailable."
            )
        status_str = str(getattr(sandbox, "status", ""))
        if status_str in {SandboxStatus.stopped.value, SandboxStatus.deleted.value}:
            raise AppError(
                ErrorCode.SANDBOX_UNAVAILABLE, f"Sandbox {sbx_id!r} is not active."
            )
        return task, sandbox

    async def read_sandbox_file(
        self,
        uow: Any,
        *,
        task_id: str,
        user_id: str,
        path: str,
        workspace_root: Path | None = None,
    ) -> bytes:
        """Read a workspace-relative file from the user's task sandbox."""
        _, sandbox = await self.verify_task_sandbox_access(
            uow, task_id=task_id, user_id=user_id
        )
        rel = validate_relative_path(path)
        if workspace_root is not None:
            resolved = resolve_in_workspace(rel, workspace_root)
            if not resolved.is_file():
                raise AppError(ErrorCode.NOT_FOUND_FILE, f"File {rel!r} not found.")
            return resolved.read_bytes()

        key = (str(sandbox.id), rel)
        if key not in self._files:
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"File {rel!r} not found.")
        return self._files[key]

    async def create_port_preview_url(
        self,
        uow: Any,
        *,
        task_id: str,
        user_id: str,
        port: int,
        ttl_seconds: int = 600,
        now: int | None = None,
    ) -> PreviewAccessGrant:
        """Authorize and sign a time-limited port preview URL for a sandbox."""
        if isinstance(port, bool) or port < MIN_EXPOSE_PORT or port > MAX_EXPOSE_PORT:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Port must be between {MIN_EXPOSE_PORT} and {MAX_EXPOSE_PORT}.",
            )
        task, sandbox = await self.verify_task_sandbox_access(
            uow, task_id=task_id, user_id=user_id
        )
        cfg = self._cfg()
        ts = now if now is not None else int(time.time())
        base = cfg.api_base_url.rstrip("/")
        raw_url = (
            f"{base}/v1/tasks/{task.id}/preview/{port}?sbx={sandbox.id}&uid={user_id}"
        )
        signed = sign_url(
            raw_url, secret=_gateway_secret(cfg), ttl_seconds=ttl_seconds, now=ts
        )
        return PreviewAccessGrant(
            task_id=str(task.id),
            sandbox_id=str(sandbox.id),
            port=port,
            preview_url=signed,
            expires_at=datetime.fromtimestamp(ts + ttl_seconds, tz=UTC),
        )

    def verify_port_preview_url(
        self, signed_url: str, *, now: int | None = None
    ) -> SignedUrlVerification:
        """Verify signature and expiration of a sandbox port preview URL."""
        cfg = self._cfg()
        return validate_signed_url(signed_url, secret=_gateway_secret(cfg), now=now)

    async def get_latest_browser_frame(
        self, uow: Any, *, task_id: str, user_id: str
    ) -> dict[str, Any] | None:
        """Return the newest browser_frame event payload for an authorized task."""
        await self.verify_task_sandbox_access(uow, task_id=task_id, user_id=user_id)
        if not hasattr(uow, "events"):
            return None
        rows = await uow.events.list_since(task_id, since_seq=0, limit=500)
        latest: dict[str, Any] | None = None
        for row in rows:
            ev = row_to_event(row)
            if ev.type == EventType.browser_frame:
                latest = ev.payload.model_dump()
        return latest


__all__ = [
    "MAX_EXPOSE_PORT",
    "MIN_EXPOSE_PORT",
    "PreviewAccessGrant",
    "SandboxGateway",
]
