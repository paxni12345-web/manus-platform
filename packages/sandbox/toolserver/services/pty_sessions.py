"""Interactive PTY session manager with bounded ring buffers and cleanup.

Callers: Toolserver shell router and standalone sandbox unit tests.
Constraints: Strictly confined to workspace root; caps session count and ring bytes.
"""

from __future__ import annotations

import fcntl
import os
import pty
import signal
import struct
import subprocess
import termios
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.sandbox import ResourceLimits


class RingTextBuffer:
    """Fixed-capacity character ring buffer indexed by monotonic stream cursor."""

    def __init__(self, max_chars: int = 262_144) -> None:
        self.max_chars = max(1024, max_chars)
        self._data = ""
        self._base_offset = 0

    def append(self, chunk: str) -> None:
        """Append chunk and trim oldest characters if capacity is exceeded."""
        if not chunk:
            return
        self._data += chunk
        overflow = len(self._data) - self.max_chars
        if overflow > 0:
            self._data = self._data[overflow:]
            self._base_offset += overflow

    def read_from(self, cursor: int = 0, max_chars: int = 65_536) -> tuple[str, int]:
        """Return (slice, next_cursor) starting cleanly from cursor."""
        start = max(cursor, self._base_offset) - self._base_offset
        if start >= len(self._data):
            return "", self._base_offset + len(self._data)
        chunk = self._data[start : start + max_chars]
        return chunk, self._base_offset + start + len(chunk)


@dataclass
class PtySession:
    """Live or exited PTY shell process paired with its output ring buffer."""

    session_id: str
    master_fd: int
    process: subprocess.Popen[bytes]
    buffer: RingTextBuffer = field(default_factory=RingTextBuffer)
    created_at: float = field(default_factory=time.monotonic)
    exit_code: int | None = None
    closed: bool = False


class PtySessionManager:
    """Manages bounded interactive PTY sessions confined to workspace_root."""

    def __init__(
        self,
        workspace_root: Path = Path("/workspace"),
        max_sessions: int = 8,
        max_buffer_chars: int = 262_144,
    ) -> None:
        self.workspace_root = workspace_root.resolve(strict=False)
        self.max_sessions = max_sessions
        self.max_buffer_chars = max_buffer_chars
        self._sessions: dict[str, PtySession] = {}

    def _confine_cwd(self, raw_cwd: str) -> Path:
        if raw_cwd in ("/workspace", "", "."):
            target = self.workspace_root
        elif raw_cwd.startswith("/workspace/"):
            target = self.workspace_root / raw_cwd.removeprefix("/workspace/")
        else:
            candidate = Path(raw_cwd)
            target = (
                candidate
                if candidate.is_absolute()
                else self.workspace_root / candidate
            )
        resolved = target.resolve(strict=False)
        if (
            resolved != self.workspace_root
            and self.workspace_root not in resolved.parents
        ):
            raise PermissionError(f"PTY cwd escapes workspace: {raw_cwd}")
        return resolved

    def _prune_or_check_capacity(self) -> None:
        for sid, sess in list(self._sessions.items()):
            self._poll_exit(sess)
            if sess.closed or sess.exit_code is not None:
                self.close_session(sid)
        if len(self._sessions) >= self.max_sessions:
            raise RuntimeError(
                f"Maximum active PTY sessions reached ({self.max_sessions})"
            )

    def open_session(
        self,
        cwd: str = "/workspace",
        shell: str = "/bin/bash",
        cols: int = 120,
        rows: int = 32,
        env: dict[str, str] | None = None,
    ) -> PtySession:
        """Spawn a new interactive PTY session inside confined cwd."""
        self._prune_or_check_capacity()
        workdir = self._confine_cwd(cwd)
        workdir.mkdir(parents=True, exist_ok=True)
        master_fd, slave_fd = pty.openpty()
        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, winsize)
        merged_env = os.environ.copy()
        merged_env.setdefault("TERM", "xterm-256color")
        if env:
            merged_env.update(env)
        try:
            proc = subprocess.Popen(  # noqa: S603
                [shell],
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                cwd=str(workdir),
                env=merged_env,
                start_new_session=True,
                close_fds=True,
            )
        except Exception:
            os.close(master_fd)
            os.close(slave_fd)
            raise
        os.close(slave_fd)
        os.set_blocking(master_fd, False)
        sid = uuid.uuid4().hex[:16]
        sess = PtySession(
            session_id=sid,
            master_fd=master_fd,
            process=proc,
            buffer=RingTextBuffer(self.max_buffer_chars),
        )
        self._sessions[sid] = sess
        return sess

    def _drain_fd(self, sess: PtySession) -> None:
        if sess.closed:
            return
        chunks: list[str] = []
        while True:
            try:
                data = os.read(sess.master_fd, 4096)
            except BlockingIOError:
                break
            except OSError:
                break
            if not data:
                break
            chunks.append(data.decode("utf-8", errors="replace"))
        if chunks:
            sess.buffer.append("".join(chunks))

    def _poll_exit(self, sess: PtySession) -> None:
        if sess.exit_code is None:
            rc = sess.process.poll()
            if rc is not None:
                sess.exit_code = rc

    def write(self, session_id: str, data: str) -> int:
        """Write UTF-8 text to an active PTY session stdin."""
        sess = self._sessions[session_id]
        if sess.closed:
            raise RuntimeError(f"PTY session {session_id} is closed")
        return os.write(sess.master_fd, data.encode("utf-8"))

    def read(
        self, session_id: str, cursor: int = 0, max_chars: int = 65_536
    ) -> tuple[str, int, bool, int | None]:
        """Drain PTY output and return (output, next_cursor, alive, exit_code)."""
        sess = self._sessions[session_id]
        self._drain_fd(sess)
        self._poll_exit(sess)
        chunk, next_cursor = sess.buffer.read_from(cursor, max_chars=max_chars)
        alive = not sess.closed and sess.exit_code is None
        return chunk, next_cursor, alive, sess.exit_code

    def close_session(self, session_id: str, grace_s: float = 0.5) -> None:
        """Terminate PTY process group and release its file descriptor."""
        sess = self._sessions.pop(session_id, None)
        if sess is None:
            return
        if sess.process.poll() is None:
            try:
                os.killpg(sess.process.pid, signal.SIGTERM)
                sess.process.wait(timeout=grace_s)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    os.killpg(sess.process.pid, signal.SIGKILL)
                except OSError:
                    pass
        if not sess.closed:
            try:
                os.close(sess.master_fd)
            except OSError:
                pass
            sess.closed = True

    def close_all(self) -> None:
        """Terminate all tracked PTY sessions during shutdown."""
        for sid in list(self._sessions):
            self.close_session(sid)

    @property
    def default_timeout_s(self) -> int:
        """Expose default timeout sourced from contracts ResourceLimits."""
        return ResourceLimits().cmd_timeout_s


__all__ = ["PtySession", "PtySessionManager", "RingTextBuffer"]
