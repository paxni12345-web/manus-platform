"""Isolated Python subprocess code runner with MPLBACKEND=Agg and artifact tracking.

Runs user-supplied Python snippets inside the confined workspace directory and
discovers newly created or updated image/data artifacts for agent delivery.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.sandbox import ExecRequest, ExecResult, ResourceLimits
from packages.sandbox.toolserver.services.process_supervisor import confine_cwd

DEFAULT_MAX_OUTPUT_BYTES = 131_072
ARTIFACT_SUFFIXES: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".svg", ".pdf", ".webp", ".gif", ".csv", ".html"}
)
_SKIP_DIRS: frozenset[str] = frozenset({".git", "__pycache__", ".venv", "node_modules"})


@dataclass(frozen=True, slots=True)
class PythonRunOutcome:
    """Structured result from an isolated Python code execution."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    duration_ms: int
    artifacts: list[str] = field(default_factory=list)

    def to_exec_result(self, session_id: str | None = None) -> ExecResult:
        """Convert to the shared contracts ExecResult model."""
        return ExecResult(
            exit_code=self.exit_code,
            stdout=self.stdout,
            stderr=self.stderr,
            timed_out=self.timed_out,
            duration_ms=self.duration_ms,
            session_id=session_id,
        )


def _snapshot_artifacts(root: Path) -> dict[str, int]:
    """Map relative artifact file paths under root to mtime_ns."""
    found: dict[str, int] = {}
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        cur_path = Path(current)
        for fname in filenames:
            fpath = cur_path / fname
            if fpath.suffix.lower() not in ARTIFACT_SUFFIXES:
                continue
            with contextlib.suppress(OSError):
                rel = fpath.relative_to(root).as_posix()
                found[rel] = fpath.stat().st_mtime_ns
    return found


class PythonRunner:
    """Executes Python code in an isolated subprocess inside workspace_root."""

    def __init__(
        self,
        workspace_root: Path = Path("/workspace"),
        *,
        default_timeout_s: int = ResourceLimits().cmd_timeout_s,
        max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
        python_executable: str = sys.executable,
    ) -> None:
        self._workspace_root = workspace_root.resolve(strict=False)
        self._default_timeout_s = default_timeout_s
        self._max_output_bytes = max_output_bytes
        self._python = python_executable

    async def run(
        self,
        code: str,
        *,
        cwd: str = "/workspace",
        timeout_s: int | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> PythonRunOutcome:
        """Run Python code in cwd=/workspace (confined) with MPLBACKEND=Agg."""
        _ = ExecRequest(command="python", cwd=cwd, timeout_s=timeout_s or 60)
        work_dir = confine_cwd(self._workspace_root, cwd)
        work_dir.mkdir(parents=True, exist_ok=True)
        effective_timeout = (
            timeout_s if timeout_s is not None else self._default_timeout_s
        )
        if effective_timeout <= 0:
            raise ValueError("timeout_s must be > 0")

        before = _snapshot_artifacts(work_dir)
        env = os.environ.copy()
        if extra_env:
            env.update(extra_env)
        env["MPLBACKEND"] = "Agg"
        env["PYTHONUNBUFFERED"] = "1"

        with tempfile.TemporaryDirectory(prefix="pyrun_") as tmp_dir:
            script_path = Path(tmp_dir) / "snippet.py"
            script_path.write_text(code, encoding="utf-8")
            env.setdefault("MPLCONFIGDIR", tmp_dir)

            t0 = time.monotonic()
            proc = await asyncio.create_subprocess_exec(
                self._python,
                str(script_path),
                cwd=str(work_dir),
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
            timed_out = False
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(), timeout=float(effective_timeout)
                )
            except TimeoutError:
                timed_out = True
                self._terminate_group(proc)
                stdout_b, stderr_b = await proc.communicate()

            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            exit_code = 124 if timed_out else (proc.returncode or 0)

        after = _snapshot_artifacts(work_dir)
        artifacts = sorted(
            rel
            for rel, mtime in after.items()
            if rel not in before or mtime != before[rel]
        )
        return PythonRunOutcome(
            exit_code=exit_code,
            stdout=stdout_b[: self._max_output_bytes].decode("utf-8", errors="replace"),
            stderr=stderr_b[: self._max_output_bytes].decode("utf-8", errors="replace"),
            timed_out=timed_out,
            duration_ms=duration_ms,
            artifacts=artifacts,
        )

    @staticmethod
    def _terminate_group(proc: asyncio.subprocess.Process) -> None:
        """Kill the entire process group of a timed-out Python subprocess."""
        if proc.pid is not None:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(proc.pid, signal.SIGKILL)
                return
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
