"""Expose a listening sandbox TCP port via a 4-hour HMAC-signed preview URL.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Verifies port is actively listening first; signed URL expires in 4h.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Final

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.signed_urls import sign_url, verify_signed_url
from packages.tools.base import SandboxPort, Tool, ToolContext
from packages.tools.errors import PolicyDenied, ToolExecutionError
from packages.tools.expose_port.schema import TOOL_SPEC, ExposePortArgs
from packages.tools.sandbox_binding import SandboxBinding

DEFAULT_PREVIEW_TTL_SECONDS: Final[int] = 4 * 3600
DEFAULT_PREVIEW_BASE_URL: Final[str] = "https://preview.manus.local"
_FALLBACK_SIGNING_KEY: Final[str] = "manus-preview-port-signing-key"
_RESERVED_PORTS: Final[frozenset[int]] = frozenset({8080})


def _resolve_secret(ctx: ToolContext, explicit: str | None) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    if ctx.settings is not None:
        for cand in (ctx.settings.sandbox.token_secret, ctx.settings.auth.jwt_secret):
            if cand is not None and cand.get_secret_value().strip():
                return cand.get_secret_value().strip()
    extra_secret = ctx.extra.get("preview_signing_secret")
    if isinstance(extra_secret, str) and extra_secret.strip():
        return extra_secret.strip()
    return _FALLBACK_SIGNING_KEY


async def _is_port_listening(sandbox: SandboxPort, port: int) -> bool:
    try:
        ports = await sandbox.list_ports()
        for entry in ports:
            if isinstance(entry, dict) and int(entry.get("port", 0)) == port:
                return True
    except ToolExecutionError:
        pass
    try:
        probe = await sandbox.request(
            "POST",
            "/ports/check",
            json_body={"port": port, "timeout_s": 1.0},
        )
        return bool(probe.get("listening") or probe.get("reachable"))
    except Exception:
        return False


def verify_preview_url(
    url: str,
    *,
    secret: str = _FALLBACK_SIGNING_KEY,
    now: int | None = None,
) -> bool:
    """Return True if the signed preview URL signature is valid and not expired."""
    return verify_signed_url(url, secret=secret, now=now)


class ExposePortTool(Tool):
    """Verify a sandbox TCP port is listening and issue a 4-hour signed preview URL."""

    args_model = ExposePortArgs
    args_schema = ExposePortArgs

    def __init__(
        self,
        *,
        base_public_url: str = DEFAULT_PREVIEW_BASE_URL,
        ttl_seconds: int = DEFAULT_PREVIEW_TTL_SECONDS,
        signing_secret: str | None = None,
        clock: Callable[[], int] | None = None,
    ) -> None:
        self._base_url = base_public_url.rstrip("/")
        self._ttl_seconds = max(60, int(ttl_seconds))
        self._signing_secret = signing_secret
        self._clock = clock

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for expose_port."""
        return TOOL_SPEC

    def _now(self) -> int:
        return int(time.time()) if self._clock is None else int(self._clock())

    async def run(self, args: ExposePortArgs, ctx: ToolContext) -> ToolResult:
        """Verify target port is listening in sandbox and return signed preview URL."""
        parsed = args if isinstance(args, ExposePortArgs) else self.validate_args(args)
        if parsed.port in _RESERVED_PORTS:
            raise PolicyDenied(
                f"Port {parsed.port} is reserved for internal sandbox ToolServer.",
                policy="port_proxy",
            )

        sandbox = SandboxBinding.from_context(ctx)
        if not await _is_port_listening(sandbox, parsed.port):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        f"Port {parsed.port} is not actively listening in the sandbox."
                    ),
                    hint=(
                        "Start the server in the background and verify it binds "
                        f"to port {parsed.port} before calling expose_port."
                    ),
                    retryable=True,
                ),
            )

        sandbox_id = str(
            ctx.sandbox_id or getattr(sandbox, "sandbox_id", None) or ctx.task_id
        )
        now_ts = self._now()
        secret = _resolve_secret(ctx, self._signing_secret)
        unsigned = f"{self._base_url}/p/{sandbox_id}/{parsed.port}/"
        signed_url = sign_url(
            unsigned, secret=secret, ttl_seconds=self._ttl_seconds, now=now_ts
        )
        expires_at = now_ts + self._ttl_seconds

        return ToolResult(
            ok=True,
            output={
                "port": parsed.port,
                "label": parsed.label,
                "preview_url": signed_url,
                "expires_at": expires_at,
                "ttl_seconds": self._ttl_seconds,
            },
        )


TOOL = ExposePortTool()


def build_tool() -> ExposePortTool:
    """Instantiate default ExposePortTool for catalog discovery."""
    return ExposePortTool()


__all__ = [
    "DEFAULT_PREVIEW_BASE_URL",
    "DEFAULT_PREVIEW_TTL_SECONDS",
    "TOOL",
    "ExposePortTool",
    "build_tool",
    "verify_preview_url",
]
