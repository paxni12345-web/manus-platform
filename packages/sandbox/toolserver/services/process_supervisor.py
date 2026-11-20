"""Subprocess supervisor running commands in isolated process groups with timeouts.

Callers: Toolserver shell router and sandbox integration tests.
Constraints: Enforces workspace cwd confinement, process-group kill, and output caps.
"""

from __future__ import annotations

import asyncio
import os
import signal
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.sandbox import ExecRequest, ExecResult, ResourceLimits


@dataclass
class BackgroundJob:
    """Tracked background subprocess running inside the sandbox."""

    job_id: str
    command: str
    process: asyncio.subprocess.Process
    output: list[str] = field(default_factory=list)
    output_bytes: int = 0
    exit_code: int | None = None


def confine_cwd(workspace_root: Path, raw_cwd: str) -> Path:
    """Resolve raw_cwd cleanly inside workspace_root and reject host escapes."""
    root = workspace_root.resolve(strict=False)
    if raw_cwd in ("", ".", "/workspace"):
        target = root
    elif raw_cwd.startswith("/workspace/"):
        target = root / raw_cwd.removeprefix("/workspace/")
    else:
        cand = Path(raw_cwd)
        target = cand if cand.is_absolute() else root / cand
    resolved = target.resolve(strict=False)
    if resolved != root and root not in resolved.parents:
        raise PermissionError(f"Command cwd escapes workspace: {raw_cwd}")
    return resolved


async def _kill_process_group(proc: asyncio.subprocess.Process) -> None:
    if proc.returncode is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except OSError:
        return
    try:
        await asyncio.wait_for(proc.wait(), timeout=1.0)
    except TimeoutError:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        await proc.wait()


async def _read_stream_capped(
    stream: asyncio.StreamReader | None, max_bytes: int
) -> str:
    if stream is None:
        return ""
    buf = bytearray()
    truncated = False
    while chunk := await stream.read(8192):
        remaining = max_bytes - len(buf)
        if remaining > 0:
            buf.extend(chunk[:remaining])
        if len(chunk) > remaining:
            truncated = True
    text = buf.decode("utf-8", errors="replace")
    return f"{text}\n...[output truncated]" if truncated else text


class ProcessSupervisor:
    """Executes foreground and background commands with process-group cleanup."""

    def __init__(
        self,
        workspace_root: Path = Path("/workspace"),
        max_output_bytes: int = 1_048_576,
        max_background_jobs: int = 16,
    ) -> None:
        self.workspace_root = workspace_root.resolve(strict=False)
        self.max_output_bytes = max_output_bytes
        self.max_background_jobs = max_background_jobs
        self._jobs: dict[str, BackgroundJob] = {}

    async def run(self, request: ExecRequest) -> ExecResult:
        """Execute a foreground command respecting timeout and output limits."""
        workdir = confine_cwd(self.workspace_root, request.cwd)
        workdir.mkdir(parents=True, exist_ok=True)
        timeout_s = request.timeout_s or ResourceLimits().cmd_timeout_s
        merged_env = os.environ.copy()
        merged_env.update(request.env)

        started = time.monotonic()
        proc = await asyncio.create_subprocess_shell(  # noqa: S604
            request.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(workdir),
            env=merged_env,
            start_new_session=True,
        )
        timed_out = False
        stdout_task = asyncio.create_task(
            _read_stream_capped(proc.stdout, self.max_output_bytes)
        )
        stderr_task = asyncio.create_task(
            _read_stream_capped(proc.stderr, self.max_output_bytes)
        )
        try:
            await asyncio.wait_for(proc.wait(), timeout=float(timeout_s))
        except TimeoutError:
            timed_out = True
            await _kill_process_group(proc)

        stdout_txt, stderr_txt = await asyncio.gather(stdout_task, stderr_task)
        elapsed_ms = int((time.monotonic() - started) * 1000)
        rc = (
            124
            if timed_out
            else (proc.returncode if proc.returncode is not None else 1)
        )
        return ExecResult(
            exit_code=rc,
            stdout=stdout_txt,
            stderr=stderr_txt,
            timed_out=timed_out,
            duration_ms=max(0, elapsed_ms),
            session_id=request.session_id,
        )

    async def start_background(self, request: ExecRequest) -> BackgroundJob:
        """Launch a detached process-group background job tracked by job_id."""
        for jid in [
            k for k, j in self._jobs.items() if j.process.returncode is not None
        ]:
            self._jobs.pop(jid, None)
        if len(self._jobs) >= self.max_background_jobs:
            raise RuntimeError(
                f"Maximum background jobs reached ({self.max_background_jobs})"
            )
        workdir = confine_cwd(self.workspace_root, request.cwd)
        workdir.mkdir(parents=True, exist_ok=True)
        merged_env = os.environ.copy()
        merged_env.update(request.env)
        proc = await asyncio.create_subprocess_shell(  # noqa: S604
            request.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(workdir),
            env=merged_env,
            start_new_session=True,
        )
        job_id = uuid.uuid4().hex[:12]
        job = BackgroundJob(job_id=job_id, command=request.command, process=proc)
        self._jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> BackgroundJob | None:
        """Return tracked background job or None if unknown."""
        return self._jobs.get(job_id)

    async def kill_job(self, job_id: str) -> bool:
        """Kill a background job's entire process group if present."""
        job = self._jobs.pop(job_id, None)
        if job is None:
            return False
        await _kill_process_group(job.process)
        job.exit_code = job.process.returncode
        return True

    async def cleanup_all(self) -> None:
        """Terminate all remaining background jobs on server shutdown."""
        for job_id in list(self._jobs):
            await self.kill_job(job_id)


__all__ = ["BackgroundJob", "ProcessSupervisor", "confine_cwd"]
