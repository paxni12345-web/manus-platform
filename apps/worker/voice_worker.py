"""Dedicated voice session worker isolated from general task workers.

Callers: apps.worker.main and worker unit tests.
Constraints: Cleanly hangs up all hosted sessions on disconnect or crash; <= 300 LOC.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from packages.contracts.realtime import VoiceSessionSpec

HangupCallback = Callable[[str, str], Awaitable[None]]


@dataclass(slots=True)
class HostedVoiceSession:
    """Runtime state for a single active voice session hosted on this worker."""

    spec: VoiceSessionSpec
    connected: bool = True
    close_reason: str | None = None


@dataclass(slots=True)
class VoiceWorker:
    """Hosts duplex voice sessions and guarantees clean hangup on disconnect/crash."""

    on_hangup: HangupCallback | None = None
    _sessions: dict[str, HostedVoiceSession] = field(default_factory=dict)

    @property
    def active_session_ids(self) -> list[str]:
        """Return IDs of currently connected voice sessions."""
        return [sid for sid, s in self._sessions.items() if s.connected]

    async def start_session(self, spec: VoiceSessionSpec) -> HostedVoiceSession:
        """Register and host a new voice session."""
        hosted = HostedVoiceSession(spec=spec, connected=True)
        self._sessions[spec.session_id] = hosted
        return hosted

    async def disconnect_session(
        self, session_id: str, *, reason: str = "client_disconnect"
    ) -> bool:
        """Cleanly close a hosted voice session and invoke hangup hook once."""
        hosted = self._sessions.get(session_id)
        if hosted is None or not hosted.connected:
            return False
        hosted.connected = False
        hosted.close_reason = reason
        if self.on_hangup is not None:
            await self.on_hangup(session_id, reason)
        return True

    async def shutdown(self, *, reason: str = "worker_shutdown") -> int:
        """Terminate all active sessions cleanly so no call hangs on worker exit."""
        closed = 0
        for session_id in list(self._sessions):
            if await self.disconnect_session(session_id, reason=reason):
                closed += 1
        return closed


__all__ = ["HostedVoiceSession", "VoiceWorker"]
