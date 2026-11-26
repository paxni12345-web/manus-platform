"""High-level GUI agent service orchestrating sessions, envs, safety, and events."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable

from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import (
    GuiActionOutcome,
    GuiActionSpec,
    GuiEnvKind,
    GuiRecordingPolicy,
    GuiSession,
    GuiSessionState,
)
from packages.gui_agent.env.base import GuiEnvironment
from packages.gui_agent.env.pool import WarmEnvPool
from packages.gui_agent.events import GuiActed, GuiEvent, GuiObserved, GuiVerified
from packages.gui_agent.safety.audit import GuiAuditLogger
from packages.gui_agent.safety.confirm_gate import ConfirmGate
from packages.gui_agent.safety.recording_policy import RecordingPolicyManager
from packages.gui_agent.safety.sensitive_screen import (
    SensitiveScreenDetector,
    TakeoverRequested,
)
from packages.gui_agent.safety.takeover_bridge import TakeoverBridge
from packages.gui_agent.session_manager import GuiSessionManager

EventSink = Callable[[GuiEvent], Awaitable[None] | None]


class GuiService:
    """Coordinates GUI sessions, sandboxed environments, safety gates, and events."""

    def __init__(
        self,
        *,
        env_pool: WarmEnvPool,
        session_manager: GuiSessionManager | None = None,
        takeover_bridge: TakeoverBridge | None = None,
        sensitive_detector: SensitiveScreenDetector | None = None,
        confirm_gate: ConfirmGate | None = None,
        audit_logger: GuiAuditLogger | None = None,
        recording_policy: RecordingPolicyManager | None = None,
        event_sink: EventSink | None = None,
    ) -> None:
        self._env_pool = env_pool
        self._sessions = session_manager or GuiSessionManager()
        self._takeover = takeover_bridge or TakeoverBridge()
        self._sensitive = sensitive_detector or SensitiveScreenDetector()
        self._confirm_gate = confirm_gate
        self._audit = audit_logger or GuiAuditLogger()
        self._recording = recording_policy or RecordingPolicyManager()
        self._event_sink = event_sink
        self._envs: dict[str, GuiEnvironment] = {}
        self._step_counters: dict[str, int] = {}

    async def start_session(
        self,
        *,
        user_id: str,
        task_id: TaskId,
        env_kind: GuiEnvKind = GuiEnvKind.linux_desktop,
        recording_policy: GuiRecordingPolicy | None = None,
    ) -> GuiSession:
        """Create a GUI session and acquire a running sandboxed environment."""
        session = self._sessions.create_session(
            user_id=user_id, task_id=task_id, env_kind=env_kind
        )
        env = await self._env_pool.acquire(env_kind)
        self._envs[session.id] = env
        self._step_counters[session.id] = 0
        if recording_policy is not None:
            self._recording.set_policy(session.id, recording_policy)
        return session

    async def execute_action(
        self,
        session_id: str,
        action: GuiActionSpec,
        *,
        ocr_text: str = "",
        target_label: str = "",
        masked_screenshot_ref: str | None = None,
    ) -> GuiActionOutcome:
        """Execute an action with Rule #16 sensitive-screen, approval, and audit."""
        session = self._sessions.get(session_id)
        env = self._envs.get(session_id)
        if session is None or env is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Active GUI session '{session_id}' not found",
            )

        step_index = self._step_counters.get(session_id, 0)
        before_shot = await env.screenshot()
        await self._emit(
            GuiObserved(
                session_id=session_id,
                step_index=step_index,
                screen_hash=before_shot.hash_digest,
                ocr_preview=ocr_text[:256],
                masked_screenshot_ref=masked_screenshot_ref,
            )
        )

        try:
            self._sensitive.assert_safe(ocr_text)
        except TakeoverRequested as exc:
            updated_session, _ = self._takeover.request_takeover(session, exc.trigger)
            self._sessions.update(updated_session)
            return GuiActionOutcome(
                ok=False,
                error=exc.reason,
                takeover_required=exc.trigger,
                screen_changed=False,
            )

        if self._confirm_gate is not None:
            confirm = await self._confirm_gate.check_and_confirm(
                session_id,
                action,
                target_label=target_label,
                masked_screenshot_ref=masked_screenshot_ref,
            )
            if not confirm.permitted:
                return GuiActionOutcome(
                    ok=False,
                    error=confirm.reason,
                    screen_changed=False,
                )

        outcome = await env.act(action)
        self._step_counters[session_id] = step_index + 1
        self._sessions.touch(session_id)
        self._audit.log_step(
            session_id,
            step_index,
            action,
            ok=outcome.ok,
            masked_screenshot_key=masked_screenshot_ref,
            masked=True,
            redacted_ocr=ocr_text[:256],
        )
        await self._emit(
            GuiActed(
                session_id=session_id,
                step_index=step_index,
                action=action,
                ok=outcome.ok,
                error=outcome.error,
            )
        )
        await self._emit(
            GuiVerified(
                session_id=session_id,
                step_index=step_index,
                status="succeeded" if outcome.ok else "failed",
                screen_changed=outcome.screen_changed,
            )
        )
        return outcome

    async def end_session(
        self,
        session_id: str,
        *,
        final_state: GuiSessionState = GuiSessionState.completed,
        destroy_env: bool = True,
    ) -> GuiSession:
        """Close the GUI session and destroy or release its environment."""
        closed = self._sessions.close_session(session_id, state=final_state)
        env = self._envs.pop(session_id, None)
        if env is not None:
            if destroy_env:
                await env.stop()
            else:
                await self._env_pool.release(env)
        return closed

    def get_active_env(self, session_id: str) -> GuiEnvironment | None:
        """Return the environment bound to session_id, if still active."""
        return self._envs.get(session_id)

    async def _emit(self, event: GuiEvent) -> None:
        if self._event_sink is None:
            return
        res = self._event_sink(event)
        if inspect.isawaitable(res):
            await res
