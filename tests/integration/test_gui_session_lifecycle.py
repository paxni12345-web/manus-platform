"""Integration test: GUI session lifecycle, takeover, release, and destroy."""

from __future__ import annotations

import pytest

from packages.contracts.common import TaskId
from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiEnvKind,
    GuiSessionState,
    GuiTakeoverTrigger,
)
from packages.contracts.takeover import TakeoverState
from packages.gui_agent.env.base import (
    GuiA11yNode,
    GuiEnvironment,
    GuiScreenshot,
    GuiSnapshot,
)
from packages.gui_agent.env.pool import WarmEnvPool
from packages.gui_agent.events import GuiActed, GuiEvent, GuiObserved, GuiVerified
from packages.gui_agent.safety.takeover_bridge import TakeoverBridge
from packages.gui_agent.service import GuiService
from packages.gui_agent.session_manager import GuiSessionManager


class _FakeGuiEnv:
    """In-memory GuiEnvironment for offline lifecycle testing."""

    def __init__(self, env_kind: GuiEnvKind) -> None:
        self._env_id = f"env-{env_kind.value}-1"
        self._env_kind = env_kind
        self._running = False
        self.stopped = False
        self.actions: list[GuiActionSpec] = []

    @property
    def env_id(self) -> str:
        return self._env_id

    @property
    def env_kind(self) -> GuiEnvKind:
        return self._env_kind

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        self._running = True

    async def stop(self) -> None:
        self._running = False
        self.stopped = True

    async def reset(self) -> None:
        self.actions.clear()

    async def screenshot(self) -> GuiScreenshot:
        return GuiScreenshot(
            image_bytes=b"png",
            width=1280,
            height=720,
            hash_digest="deadbeef",
        )

    async def act(self, action: GuiActionSpec) -> GuiActionOutcome:
        self.actions.append(action)
        return GuiActionOutcome(ok=True, screen_changed=True)

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        return ()

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        return GuiSnapshot(env_id=self._env_id, env_kind=self._env_kind, label=label)

    async def restore(self, snapshot: GuiSnapshot) -> None:
        _ = snapshot


@pytest.mark.integration
@pytest.mark.asyncio
async def test_gui_session_lifecycle_takeover_and_destroy() -> None:
    created_envs: list[_FakeGuiEnv] = []

    def factory(kind: GuiEnvKind) -> GuiEnvironment:
        env = _FakeGuiEnv(kind)
        created_envs.append(env)
        return env

    pool = WarmEnvPool(factory, max_idle_per_kind=2)
    sessions = GuiSessionManager()
    takeover = TakeoverBridge()
    events: list[GuiEvent] = []
    service = GuiService(
        env_pool=pool,
        session_manager=sessions,
        takeover_bridge=takeover,
        event_sink=events.append,
    )

    session = await service.start_session(
        user_id="user-1",
        task_id=TaskId("task-gui-1"),
        env_kind=GuiEnvKind.linux_desktop,
    )
    assert session.state == GuiSessionState.running
    assert len(created_envs) == 1
    assert created_envs[0].is_running

    # Normal agent action
    click = GuiActionSpec(kind=GuiActionKind.click, x=120, y=240)
    outcome = await service.execute_action(
        session.id,
        click,
        ocr_text="Dashboard Home",
        masked_screenshot_ref="s3://masked/step0.png",
    )
    assert outcome.ok
    assert any(isinstance(e, GuiObserved) for e in events)
    assert any(isinstance(e, GuiActed) for e in events)
    assert any(isinstance(e, GuiVerified) for e in events)

    # Sensitive screen triggers mandatory takeover
    otp_outcome = await service.execute_action(
        session.id,
        GuiActionSpec(kind=GuiActionKind.type, text="123456"),
        ocr_text="Enter your OTP verification code",
    )
    assert not otp_outcome.ok
    assert otp_outcome.takeover_required == GuiTakeoverTrigger.otp
    paused = sessions.get(session.id)
    assert paused is not None
    assert paused.state == GuiSessionState.takeover_active

    # Operator connects and releases takeover back to agent
    active_req = takeover.activate_takeover(session.id)
    assert active_req.state == TakeoverState.active
    resumed, released_req = takeover.release_takeover(paused)
    sessions.update(resumed)
    assert released_req.state == TakeoverState.released
    assert resumed.state == GuiSessionState.running

    # End session and verify environment is destroyed
    closed = await service.end_session(session.id, destroy_env=True)
    assert closed.state == GuiSessionState.completed
    assert service.get_active_env(session.id) is None
    assert created_envs[0].stopped
    assert not created_envs[0].is_running
