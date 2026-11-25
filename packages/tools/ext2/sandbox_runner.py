"""Sandbox command execution helper with timeout cleanup for ext2 tools.

Callers: ext2 tools that invoke CLI utilities or scripts inside SandboxPort.
Constraints: Uses ToolContext.sandbox (SandboxPort) only; no direct subprocess/apps.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from dataclasses import dataclass

from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolTimeout
from packages.tools.ext2.limits import get_limits


@dataclass(frozen=True, slots=True)
class SandboxRunResult:
    """Normalized outcome from executing a command inside the sandbox."""

    ok: bool
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


async def run_in_sandbox(
    ctx: ToolContext,
    command: str,
    *,
    cwd: str = "/workspace",
    category: str = "general",
    timeout_s: int | None = None,
    env: dict[str, str] | None = None,
    session_id: str | None = None,
) -> SandboxRunResult:
    """Execute a command in ctx.sandbox with bounded timeout and session cleanup."""
    if ctx.sandbox is None:
        raise SandboxUnavailable(
            "Sandbox is required to run this tool",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )

    effective_timeout = (
        timeout_s if timeout_s is not None else get_limits(category).timeout_s
    )

    try:
        raw = await asyncio.wait_for(
            ctx.sandbox.exec_shell(
                command,
                cwd=cwd,
                timeout_s=effective_timeout,
                env=env,
                session_id=session_id,
            ),
            timeout=float(effective_timeout),
        )
    except TimeoutError as exc:
        if session_id is not None:
            with suppress(Exception):
                await ctx.sandbox.kill_session(session_id)
        raise ToolTimeout(
            f"Sandbox command timed out after {effective_timeout}s",
            timeout_s=effective_timeout,
        ) from exc

    exit_code = int(raw.get("exit_code", 0))
    stdout = str(raw.get("stdout", ""))
    stderr = str(raw.get("stderr", ""))
    timed_out = bool(raw.get("timed_out", False))
    if timed_out:
        raise ToolTimeout(
            f"Sandbox command timed out after {effective_timeout}s",
            timeout_s=effective_timeout,
        )
    return SandboxRunResult(
        ok=exit_code == 0,
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        timed_out=False,
    )


__all__ = ["SandboxRunResult", "run_in_sandbox"]
