"""Temporary signed public preview URL mapping for sandbox listening ports.

Callers: API port preview proxy routes, expose_port tool, and proxy unit tests.
Constraints: Uses HMAC signed URLs with expiration; revokes immediately on stop.
"""

from __future__ import annotations

import importlib
import re
import time
from collections.abc import Callable, Iterable, Mapping
from typing import Any, Final
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from packages.config import Settings, get_settings
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxStatus
from packages.observability import get_logger
from packages.sandbox.manager import SandboxManager
from packages.security.signed_urls import sign_url, validate_signed_url

_logger = get_logger(__name__)
_RESERVED_PORTS: Final[frozenset[int]] = frozenset({8080})
_INACTIVE_STATUSES: Final[frozenset[SandboxStatus]] = frozenset(
    {SandboxStatus.stopped, SandboxStatus.deleted}
)
_PREVIEW_PATH_RE: Final[re.Pattern[str]] = re.compile(
    r"^/p/(?P<sandbox_id>[A-Za-z0-9_-]+)/(?P<port>\d+)(?P<subpath>/.*)?$"
)


class ExposedPortRecord(BaseModel):
    """Active port-forwarding grant binding a sandbox port to a signed preview URL."""

    model_config = ConfigDict(frozen=True)

    sandbox_id: str
    port: int = Field(ge=1, le=65535)
    target_url: str
    preview_url: str
    expires_at: int
    task_id: str | None = None


def _resolve_signing_secret(
    secret: str | SecretStr | None, settings: Settings
) -> str | SecretStr:
    if secret is not None:
        raw = secret.get_secret_value() if isinstance(secret, SecretStr) else secret
        if raw.strip():
            return secret
    for candidate in (settings.sandbox.token_secret, settings.auth.jwt_secret):
        if candidate is not None and candidate.get_secret_value().strip():
            return candidate
    raise AppError(
        ErrorCode.INTERNAL_ERROR, "Port proxy URL signing secret is not configured."
    )


class SandboxPortProxyManager:
    """Manages temporary signed URLs forwarding HTTP previews into sandbox ports."""

    def __init__(
        self,
        *,
        base_public_url: str = "https://preview.manus.local",
        secret: str | SecretStr | None = None,
        settings: Settings | None = None,
        default_ttl_seconds: int | None = None,
        clock: Callable[[], int] | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self._base_url = base_public_url.rstrip("/")
        self._secret = _resolve_signing_secret(secret, cfg)
        self._default_ttl = (
            default_ttl_seconds
            if default_ttl_seconds is not None
            else cfg.s3.presign_ttl_seconds
        )
        if self._default_ttl <= 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "default_ttl_seconds must be > 0"
            )
        self._clock = clock
        self._exposed: dict[tuple[str, int], ExposedPortRecord] = {}

    def _now(self, override: int | None = None) -> int:
        if override is not None:
            return int(override)
        return int(time.time()) if self._clock is None else int(self._clock())

    def expose_port(
        self,
        sandbox_id: str,
        port: int,
        *,
        target_host: str = "127.0.0.1",
        target_scheme: str = "http",
        task_id: str | None = None,
        ttl_seconds: int | None = None,
        listening_ports: Iterable[int] | None = None,
        now: int | None = None,
    ) -> ExposedPortRecord:
        """Create a signed temporary preview URL for an exposed sandbox port."""
        sid = sandbox_id.strip()
        if not sid:
            raise AppError(ErrorCode.VALIDATION_ERROR, "sandbox_id must be non-empty")
        if port < 1 or port > 65535:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Port out of range (1..65535): {port}"
            )
        if port in _RESERVED_PORTS:
            raise AppError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"Internal sandbox control port {port} cannot be exposed.",
            )
        if listening_ports is not None and port not in set(listening_ports):
            raise AppError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"Port {port} is not actively listening inside sandbox {sid}.",
            )
        ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl
        current_ts = self._now(now)
        raw_url = f"{self._base_url}/p/{sid}/{port}"
        signed = sign_url(raw_url, secret=self._secret, ttl_seconds=ttl, now=current_ts)
        record = ExposedPortRecord(
            sandbox_id=sid,
            port=port,
            target_url=f"{target_scheme}://{target_host}:{port}",
            preview_url=signed,
            expires_at=current_ts + ttl,
            task_id=task_id,
        )
        self._exposed[(sid, port)] = record
        _logger.info(
            "port_proxy.exposed",
            sandbox_id=sid,
            port=port,
            expires_at=record.expires_at,
        )
        return record

    async def expose_sandbox_port(
        self,
        manager: SandboxManager,
        task_id: str,
        port: int,
        *,
        ttl_seconds: int | None = None,
        verify_listening: bool = True,
        now: int | None = None,
    ) -> ExposedPortRecord:
        """Validate active sandbox, verify listening port via ToolServer, and sign."""
        info = await manager.get(task_id)
        if info is None or info.status in _INACTIVE_STATUSES:
            raise AppError(
                ErrorCode.SANDBOX_UNAVAILABLE,
                f"Cannot expose port on inactive sandbox for task {task_id}.",
            )
        listening: list[int] | None = None
        if verify_listening:
            ports_data = await manager.get_client(info, task_id=task_id).list_ports()
            listening = [int(item["port"]) for item in ports_data if "port" in item]
        host = urlsplit(info.endpoint or "http://127.0.0.1").hostname or "127.0.0.1"
        return self.expose_port(
            str(info.id),
            port,
            target_host=host,
            task_id=task_id,
            ttl_seconds=ttl_seconds,
            listening_ports=listening,
            now=now,
        )

    def revoke_port(self, sandbox_id: str, port: int) -> bool:
        """Revoke exposure for one specific sandbox port."""
        return self._exposed.pop((sandbox_id, port), None) is not None

    def revoke_sandbox(self, sandbox_id: str) -> int:
        """Revoke all exposed preview ports when a sandbox stops or is deleted."""
        keys = [key for key in self._exposed if key[0] == sandbox_id]
        for key in keys:
            del self._exposed[key]
        return len(keys)

    def on_sandbox_stopped(self, sandbox_id: str) -> int:
        """Lifecycle hook revoking preview routes as soon as sandbox stops."""
        return self.revoke_sandbox(sandbox_id)

    def list_exposed(self, sandbox_id: str | None = None) -> list[ExposedPortRecord]:
        """Return currently exposed active port records."""
        return [
            rec
            for (sid, _), rec in sorted(self._exposed.items())
            if sandbox_id is None or sid == sandbox_id
        ]

    def resolve_preview_url(
        self, url: str, *, now: int | None = None
    ) -> ExposedPortRecord:
        """Validate signed preview URL, expiry, and active exposure grant."""
        current_ts = self._now(now)
        verified = validate_signed_url(url, secret=self._secret, now=current_ts)
        match = _PREVIEW_PATH_RE.match(verified.path)
        if match is None:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Invalid sandbox preview URL path."
            )
        sid = match.group("sandbox_id")
        port = int(match.group("port"))
        record = self._exposed.get((sid, port))
        if record is None:
            raise AppError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"Port {port} on sandbox {sid} is not exposed or was closed.",
            )
        if current_ts > record.expires_at:
            raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "Preview URL has expired.")
        return record

    async def forward_request(
        self,
        url: str,
        *,
        method: str = "GET",
        subpath: str = "/",
        headers: Mapping[str, str] | None = None,
        content: bytes | None = None,
        transport: Any = None,
        timeout_s: float = 15.0,
        now: int | None = None,
    ) -> Any:
        """Validate preview URL and proxy HTTP request to the sandbox target port."""
        record = self.resolve_preview_url(url, now=now)
        httpx = importlib.import_module("httpx")
        rel = subpath if subpath.startswith("/") else f"/{subpath}"
        async with httpx.AsyncClient(
            base_url=record.target_url, transport=transport, timeout=timeout_s
        ) as client:
            return await client.request(
                method, rel, headers=dict(headers or {}), content=content
            )


__all__ = ["ExposedPortRecord", "SandboxPortProxyManager"]
