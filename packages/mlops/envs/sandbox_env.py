"""Sandboxed RL environment base with guaranteed session cleanup."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Protocol
from uuid import uuid4


class SandboxBackend(Protocol):
    """Protocol for isolated file/shell/browser sandbox execution."""

    def open_session(self, task_id: str) -> str:
        """Create an isolated sandbox session and return its session_id."""
        ...

    def exec_action(self, session_id: str, action: Mapping[str, Any]) -> dict[str, Any]:
        """Execute one action inside the sandbox and return updated state."""
        ...

    def close_session(self, session_id: str) -> None:
        """Tear down and release all resources for `session_id`."""
        ...


@dataclass(slots=True)
class InMemorySandboxBackend:
    """Deterministic in-memory sandbox backend for offline unit testing."""

    active_sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    closed_sessions: list[str] = field(default_factory=list)

    def open_session(self, task_id: str) -> str:
        """Open a new in-memory sandbox session."""
        session_id = f"sbx_{uuid4().hex[:12]}"
        self.active_sessions[session_id] = {
            "task_id": task_id,
            "steps": 0,
            "files": {},
            "shell_history": [],
            "browser_url": "about:blank",
            "completed": False,
        }
        return session_id

    def exec_action(self, session_id: str, action: Mapping[str, Any]) -> dict[str, Any]:
        """Simulate file, shell, browser, or complete actions."""
        if session_id not in self.active_sessions:
            raise RuntimeError(f"Sandbox session {session_id!r} is not active")
        state = self.active_sessions[session_id]
        state["steps"] = int(state["steps"]) + 1
        kind = action.get("kind")
        if kind == "write_file":
            files = dict(state["files"])
            files[str(action["path"])] = str(action.get("content", ""))
            state["files"] = files
        elif kind == "shell":
            history = list(state["shell_history"])
            history.append(str(action.get("cmd", "")))
            state["shell_history"] = history
        elif kind == "navigate":
            state["browser_url"] = str(action.get("url", "about:blank"))
        elif kind == "complete":
            state["completed"] = True
        return dict(state)

    def close_session(self, session_id: str) -> None:
        """Close session idempotently and record closure."""
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
            self.closed_sessions.append(session_id)


class _SandboxVerifier:
    family: str = "sandbox"

    def verify(self, state: Mapping[str, Any]) -> tuple[bool, float]:
        passed = bool(state.get("completed")) and not bool(
            state.get("policy_violation")
        )
        return passed, 1.0 if passed else 0.0


class SandboxEnvironment:
    """Environment wrapper that guarantees sandbox cleanup after every episode."""

    family: str = "sandbox"

    def __init__(
        self,
        backend: SandboxBackend | None = None,
        *,
        max_steps: int = 20,
    ) -> None:
        self._backend: SandboxBackend = backend or InMemorySandboxBackend()
        self._max_steps = max_steps
        self._session_id: str | None = None
        self.verifier = _SandboxVerifier()

    def reset(self, task_id: str | None = None) -> dict[str, Any]:
        """Close any prior session and open a fresh sandbox session."""
        self.close()
        resolved = task_id or "sandbox_default"
        self._session_id = self._backend.open_session(resolved)
        return {"task_id": resolved, "steps": 0, "completed": False}

    def step(self, action: dict[str, Any]) -> tuple[dict[str, Any], float, bool]:
        """Run one action; closes the sandbox automatically when episode finishes."""
        if self._session_id is None:
            raise RuntimeError("Environment must be reset() before step()")
        try:
            obs = self._backend.exec_action(self._session_id, action)
            passed, reward = self.verifier.verify(obs)
            done = passed or int(obs.get("steps", 0)) >= self._max_steps
        except Exception:
            self.close()
            raise
        if done:
            self.close()
        return obs, reward, done

    def close(self) -> None:
        """Release the active sandbox session if open."""
        if self._session_id is not None:
            self._backend.close_session(self._session_id)
            self._session_id = None

    def __enter__(self) -> SandboxEnvironment:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()
